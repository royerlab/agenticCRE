#!/usr/bin/env python
"""Serve a multiscale OME-Zarr store to a browser on your laptop.

The store stays on the HPC filesystem. This script starts Neuroglancer's own
HTTP server on the login node, bound to the loopback interface, and adds one
static route to it so a single port serves two things:

  /v/<token>/    the Neuroglancer front-end, from the bundled static client
                 inside the installed ``neuroglancer`` package
  /zarrdata/...  the OME-Zarr store, as plain static files

Nothing is fetched from the internet, so the page works on a laptop that cannot
reach an external CDN. Neuroglancer reads the OME-Zarr pyramid over HTTP and
only requests the resolution level it needs to draw the current view, so the
full array is never loaded into memory.

Why the front-end has to be served this way: the client bundled in the
``neuroglancer`` wheel is the Python-linked build. It derives a viewer token
from its own URL path and pulls its state from this server. Serving that bundle
at ``/`` with a ``#!`` state fragment fails with "Failed to determine token from
URL" and renders a blank page. Neuroglancer's own server must hand out the URL.

You reach it by forwarding the port over SSH. The script prints the command.

Requires the ``neuroglancer`` package on ``PYTHONPATH``. It is installed with
``--no-deps`` outside the conda environment, into a directory that is a sibling
of the data tree rather than inside it. ``viscy`` already supplies the
dependencies that matter here (numpy, tornado), and ``--no-deps`` keeps the
install from shadowing them. Set the path first:

    module load anaconda
    export PYTHONPATH=/hpc/scratch/group.data.science/yang-joon.kim/agenticCRE-validation-pylibs
    conda activate viscy
    python 03_serve.py --zarr-root <store>

If you launch it with ``conda run`` instead of activating the environment, pass
``--no-capture-output``. Without that flag conda buffers stdout and you will not
see the tunnel command or the URL until the server exits.
"""

from __future__ import annotations

import argparse
import concurrent.futures
import json
import os
import re
import signal
import socket
import sys
import threading
import urllib.error
import urllib.request
from pathlib import Path

DATA_PREFIX = "/zarrdata"


# --------------------------------------------------------------------------
# store inspection
# --------------------------------------------------------------------------


def list_multiscale_groups(zarr_root: Path) -> list[str]:
    """Every store-relative group path that holds ``multiscales`` metadata.

    An iohub HCS store nests the image group under ``Row/Col/FOV``, so the
    metadata is not at the store root. A plain FOV-layout store has it at the
    root. Sorted, so the default choice is reproducible.
    """
    candidates = []
    for zattrs in zarr_root.rglob(".zattrs"):
        try:
            meta = json.loads(zattrs.read_text())
        except (OSError, json.JSONDecodeError):
            continue
        if "multiscales" in meta:
            rel = zattrs.parent.relative_to(zarr_root).as_posix()
            candidates.append("" if rel == "." else rel)
    candidates.sort()
    return candidates


def resolve_group(zarr_root: Path, requested: str | None) -> str:
    """Choose which image group to serve, and say so when there are several."""
    groups = list_multiscale_groups(zarr_root)
    if not groups:
        raise SystemExit(
            f"no group with 'multiscales' metadata found under {zarr_root}\n"
            "This does not look like an OME-Zarr store."
        )

    if requested is not None:
        wanted = requested.strip("/")
        if wanted not in groups:
            shown = "\n  ".join(groups[:20])
            more = f"\n  ... and {len(groups) - 20} more" if len(groups) > 20 else ""
            raise SystemExit(
                f"--position {requested!r} is not an image group in this store.\n"
                f"Available:\n  {shown}{more}"
            )
        return wanted

    if len(groups) > 1:
        print(
            f"note: this store has {len(groups)} image groups (positions). "
            f"Serving {groups[0]!r}. Pass --position to pick another; "
            f"the next few are {groups[1:4]}.",
            file=sys.stderr,
        )
    return groups[0]


def zarr_url_scheme(group_dir: Path) -> str:
    """Pick the Neuroglancer driver that matches the on-disk zarr version."""
    if (group_dir / ".zgroup").exists():
        return "zarr2"
    if (group_dir / "zarr.json").exists():
        return "zarr3"
    raise SystemExit(
        f"{group_dir} has neither .zgroup (zarr v2) nor zarr.json (zarr v3)"
    )


def read_store_info(zarr_root: Path, group_rel: str) -> dict:
    """Pull the axes, pyramid levels, and channel names out of the metadata."""
    group_dir = zarr_root / group_rel if group_rel else zarr_root
    meta = json.loads((group_dir / ".zattrs").read_text())
    multiscale = meta["multiscales"][0]

    axes = [
        {"name": axis["name"], "type": axis.get("type", "space")}
        for axis in multiscale["axes"]
    ]

    levels = []
    for dataset in multiscale["datasets"]:
        arr_meta_path = group_dir / dataset["path"] / ".zarray"
        shape = dtype = None
        if arr_meta_path.exists():
            arr_meta = json.loads(arr_meta_path.read_text())
            shape = tuple(arr_meta["shape"])
            dtype = arr_meta["dtype"]
        scales = [
            t["scale"]
            for t in dataset.get("coordinateTransformations", [])
            if t.get("type") == "scale"
        ]
        levels.append(
            {
                "path": dataset["path"],
                "shape": shape,
                "dtype": dtype,
                "scale": scales[0] if scales else None,
            }
        )

    channels = []
    for channel in meta.get("omero", {}).get("channels", []):
        window = channel.get("window", {})
        channels.append(
            {
                "label": channel.get("label", ""),
                "color": channel.get("color", "FFFFFF"),
                "start": float(window.get("start", 0.0)),
                "end": float(window.get("end", 65535.0)),
            }
        )

    return {"axes": axes, "levels": levels, "channels": channels}


def compute_display_ranges(
    zarr_root: Path, group_rel: str, info: dict, max_samples: int = 4_000_000
) -> None:
    """Set each channel's display range from the actual pixel values.

    An OME-Zarr ``omero`` window often records the dtype limits rather than the
    real intensity range. A uint16 store whose signal sits near 2000 then renders
    as a black screen with a 0-65535 window, which reads as a broken viewer.
    Sample the coarsest pyramid level instead and take percentiles.

    Falls back to the recorded window on any failure, so a store this cannot
    read still serves.
    """
    import numpy as np
    import zarr

    group_dir = zarr_root / group_rel if group_rel else zarr_root
    coarsest = info["levels"][-1]
    channel_axis = next(
        (i for i, a in enumerate(info["axes"]) if a["type"] == "channel"), None
    )
    if channel_axis is None or not info["channels"]:
        return

    try:
        arr = zarr.open(str(group_dir / coarsest["path"]), mode="r")
        # stride the spatial axes so a single-level store stays cheap to read
        per_channel = max(1, int(np.prod(arr.shape)) // max(1, arr.shape[channel_axis]))
        stride = max(1, int((per_channel / max_samples) ** (1 / 3)))

        for index, channel in enumerate(info["channels"]):
            selector: list = [slice(None)] * arr.ndim
            selector[channel_axis] = index
            for axis, meta in enumerate(info["axes"]):
                if meta["type"] == "space":
                    selector[axis] = slice(None, None, stride)
                elif meta["type"] == "time":
                    selector[axis] = 0
            sample = np.asarray(arr[tuple(selector)])
            if sample.size == 0:
                continue
            lo = float(np.percentile(sample, 1.0))
            hi = float(np.percentile(sample, 99.9))
            if hi > lo:
                channel["start"], channel["end"] = lo, hi
                channel["autoranged"] = True
    except Exception as exc:  # keep serving on the recorded window
        print(
            f"note: could not compute display ranges ({exc}); "
            "using the omero window from the metadata",
            file=sys.stderr,
        )


def warn_about_metadata(info: dict) -> None:
    """Flag pyramid metadata that will make the viewer misbehave."""
    scales = [lv["scale"] for lv in info["levels"]]
    if len(scales) > 1 and any(s is None for s in scales):
        print(
            "WARNING: at least one pyramid level has no 'scale' coordinate "
            "transformation. Neuroglancer cannot align levels without it and "
            "will draw the coarse levels at the wrong size.",
            file=sys.stderr,
        )
        return
    # a coarser level must have a LARGER voxel; iohub 0.1.0 initialize_pyramid
    # writes the reciprocal, which shrinks each level instead
    for finer, coarser in zip(scales, scales[1:]):
        if finer and coarser and any(c < f for f, c in zip(finer, coarser)):
            print(
                "WARNING: pyramid scales decrease as resolution decreases "
                f"({finer} -> {coarser}). A downsampled level must have a "
                "larger voxel size. The viewer will misalign the levels. "
                "iohub's initialize_pyramid divides the scale instead of "
                "multiplying it; rewrite the transforms with set_transform.",
                file=sys.stderr,
            )
            return


# --------------------------------------------------------------------------
# viewer state
# --------------------------------------------------------------------------


def _shader(color_hex: str, lo: float, hi: float) -> str:
    """Map the stored intensity range onto this channel's colour."""
    if lo >= hi:  # guard against a degenerate omero window
        lo, hi = 0.0, 65535.0
    try:
        r = int(color_hex[0:2], 16) / 255.0
        g = int(color_hex[2:4], 16) / 255.0
        b = int(color_hex[4:6], 16) / 255.0
    except (ValueError, IndexError):
        r = g = b = 1.0
    emit = (
        "emitGrayscale(v)"
        if r == g == b
        else f"emitRGB(vec3({r:.3f} * v, {g:.3f} * v, {b:.3f} * v))"
    )
    return (
        f"#uicontrol invlerp normalized(range=[{lo:.0f}, {hi:.0f}])\n"
        "void main() {\n"
        "  float v = normalized();\n"
        f"  {emit};\n"
        "}\n"
    )


def configure_viewer(viewer, source: str, info: dict) -> None:
    """One image layer per channel, positioned at the middle of the volume."""
    import neuroglancer

    channel_axis = next(
        (i for i, a in enumerate(info["axes"]) if a["type"] == "channel"), None
    )
    channels = info["channels"]

    with viewer.txn() as state:
        if channels and channel_axis is not None:
            for index, channel in enumerate(channels):
                state.layers.append(
                    name=channel["label"] or f"channel{index}",
                    layer=neuroglancer.ImageLayer(
                        source=source,
                        shader=_shader(
                            channel["color"], channel["start"], channel["end"]
                        ),
                        # the channel axis becomes a layer-local dimension, so
                        # the per-layer local position selects the channel
                        local_position=[float(index)],
                    ),
                    opacity=1.0 if index == 0 else 0.6,
                )
        else:
            state.layers.append(
                name="image", layer=neuroglancer.ImageLayer(source=source)
            )

        state.layout = "4panel"

        # Centre the view in the volume. The zoom and the choice of display axes
        # are left at Neuroglancer's defaults on purpose: setting
        # cross_section_scale or display_dimensions from this script produced a
        # worse view than the defaults (the scale bar jumped to metres and the
        # time axis stayed on screen), so the two clicks it takes to adjust the
        # zoom in the UI beat a wrong guess baked into the URL.
        shape = info["levels"][0]["shape"]
        if shape and len(shape) == len(info["axes"]):
            shown = {
                i
                for i, a in enumerate(info["axes"])
                if a["type"] in ("space", "time")
            }
            state.position = [
                shape[i] / 2 if i in shown else 0 for i in range(len(shape))
            ]


# --------------------------------------------------------------------------
# server
# --------------------------------------------------------------------------


def add_zarr_route(server, zarr_root: Path, timeout: float = 15.0) -> None:
    """Serve the zarr store under DATA_PREFIX on Neuroglancer's own port.

    The route is added on the server's event loop thread, because mutating the
    Tornado router from another thread while the loop is running is not safe.
    """
    import tornado.web

    done: concurrent.futures.Future = concurrent.futures.Future()

    def register() -> None:
        try:
            server.app.add_handlers(
                r".*",
                [
                    (
                        rf"{DATA_PREFIX}/(.*)",
                        tornado.web.StaticFileHandler,
                        {"path": str(zarr_root)},
                    )
                ],
            )
            done.set_result(None)
        except Exception as exc:  # surface it on the calling thread
            done.set_exception(exc)

    server.loop.call_soon_threadsafe(register)
    done.result(timeout=timeout)


def guess_ssh_host() -> str:
    """The hostname the user should put in the ssh command."""
    host = socket.gethostname()
    fqdn = socket.getfqdn()
    return fqdn if "." in fqdn and fqdn.startswith(host) else host


# --------------------------------------------------------------------------
# self test
# --------------------------------------------------------------------------


def _fetch(url: str) -> tuple[int, bytes]:
    try:
        with urllib.request.urlopen(url, timeout=20) as resp:
            return resp.status, resp.read()
    except urllib.error.HTTPError as exc:
        return exc.code, b""
    except urllib.error.URLError as exc:
        print(f"  (connection failed: {exc})", file=sys.stderr)
        return 0, b""


def self_test(
    base_url: str, viewer_url: str, group_rel: str, info: dict
) -> bool:
    """Fetch the front-end, its assets, the zarr metadata, and a real chunk."""
    group = f"{base_url}{DATA_PREFIX}"
    if group_rel:
        group = f"{group}/{group_rel}"

    ok = True
    print("\n--- self test -----------------------------------------------")

    status, page = _fetch(viewer_url)
    good = status == 200 and b"<!doctype html>" in page[:200].lower()
    ok &= good
    print(f"[{'ok' if good else 'FAIL'}] GET viewer page -> {status}, "
          f"{len(page)} bytes")

    assets = re.findall(rb'src="([^"]+)"', page) + re.findall(
        rb'href="([^"]+)"', page
    )
    for asset in assets:
        name = asset.decode()
        if name.startswith(("http://", "https://", "//")):
            ok = False
            print(f"[FAIL] front-end requests an EXTERNAL url: {name}")
            continue
        status, blob = _fetch(viewer_url.rstrip("/") + "/" + name.lstrip("/"))
        good = status == 200 and len(blob) > 0
        ok &= good
        print(f"[{'ok' if good else 'FAIL'}] GET asset {name} -> {status}, "
              f"{len(blob)} bytes")

    for name in (".zattrs", ".zgroup"):
        status, body = _fetch(f"{group}/{name}")
        good = status == 200 and body.strip().startswith(b"{")
        ok &= good
        print(f"[{'ok' if good else 'FAIL'}] GET {DATA_PREFIX}/{group_rel}/"
              f"{name} -> {status}, {len(body)} bytes")

    level = info["levels"][0]
    status, body = _fetch(f"{group}/{level['path']}/.zarray")
    good = status == 200
    ok &= good
    print(f"[{'ok' if good else 'FAIL'}] GET level {level['path']}/.zarray -> "
          f"{status}, {len(body)} bytes")

    if good:
        arr_meta = json.loads(body)
        shape, chunks = arr_meta["shape"], arr_meta["chunks"]
        sep = arr_meta.get("dimension_separator", ".")
        index = [
            min((s // 2) // c, (s - 1) // c) if c else 0
            for s, c in zip(shape, chunks)
        ]
        key = sep.join(str(i) for i in index)
        status, body = _fetch(f"{group}/{level['path']}/{key}")
        good = status == 200 and len(body) > 0
        ok &= good
        print(f"[{'ok' if good else 'FAIL'}] GET chunk {level['path']}/{key} -> "
              f"{status}, {len(body)} bytes (compressed)")

    print("--- self test:", "PASS" if ok else "FAIL",
          "----------------------------------")
    return ok


# --------------------------------------------------------------------------


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Serve a multiscale OME-Zarr store to a browser over an "
        "SSH tunnel."
    )
    parser.add_argument(
        "--zarr-root", required=True, type=Path, help="path to the OME-Zarr store"
    )
    parser.add_argument("--port", type=int, default=9999, help="port to bind")
    parser.add_argument(
        "--position",
        default=None,
        help="which image group to serve, as a store-relative path such as "
        "'A/1/0'. Defaults to the first one. A multi-position acquisition has "
        "one group per field of view, and only one is served at a time.",
    )
    parser.add_argument(
        "--bind",
        default="127.0.0.1",
        help="interface to bind. Keep this on loopback: this is a shared login "
        "node, and 0.0.0.0 would expose the data to every other user.",
    )
    parser.add_argument(
        "--no-autorange",
        action="store_true",
        help="do not sample the data for display ranges; use the omero window "
        "recorded in the metadata, even if that is the full dtype range",
    )
    parser.add_argument(
        "--self-test",
        action="store_true",
        help="fetch the front-end, its assets, the zarr metadata and one real "
        "chunk through the bound port, print the results, then exit",
    )
    args = parser.parse_args()

    zarr_root = args.zarr_root.expanduser().resolve()
    if not zarr_root.is_dir():
        raise SystemExit(f"--zarr-root is not a directory: {zarr_root}")

    if args.bind not in ("127.0.0.1", "localhost", "::1"):
        print(
            f"WARNING: binding to {args.bind} exposes this store to every other "
            "user of this shared node. Use 127.0.0.1 and an SSH tunnel.",
            file=sys.stderr,
        )

    try:
        import neuroglancer
        from neuroglancer import server as ng_server
    except ImportError:
        raise SystemExit(
            "cannot import neuroglancer.\n"
            "Install it outside the conda env and put it on PYTHONPATH:\n"
            "  pip install --target=<dir> --no-deps neuroglancer\n"
            "  export PYTHONPATH=<dir>"
        )

    import neuroglancer.static

    client_dir = Path(neuroglancer.static.__file__).parent / "client"
    if not (client_dir / "index.html").is_file():
        raise SystemExit(
            f"the neuroglancer package at {client_dir} ships no front-end.\n"
            "This wheel was built without the client. Reinstall from PyPI."
        )

    group_rel = resolve_group(zarr_root, args.position)
    group_dir = zarr_root / group_rel if group_rel else zarr_root
    scheme = zarr_url_scheme(group_dir)
    info = read_store_info(zarr_root, group_rel)
    warn_about_metadata(info)
    if not args.no_autorange:
        compute_display_ranges(zarr_root, group_rel, info)

    ng_server.set_server_bind_address(
        bind_address=args.bind, bind_port=args.port
    )
    try:
        ng_server.start()
    except OSError as exc:
        raise SystemExit(
            f"cannot bind {args.bind}:{args.port} ({exc}).\n"
            "Another process may hold that port. Pass a different --port."
        )

    add_zarr_route(ng_server.global_server, zarr_root)

    base_url = f"http://127.0.0.1:{args.port}"
    source = f"{scheme}://{base_url}{DATA_PREFIX}"
    if group_rel:
        source = f"{source}/{group_rel}"

    viewer = neuroglancer.Viewer()
    configure_viewer(viewer, source, info)
    viewer_url = viewer.get_viewer_url()

    host = guess_ssh_host()
    level0 = info["levels"][0]
    widths = ", ".join(
        str(lv["shape"][-1]) for lv in info["levels"] if lv["shape"]
    )

    print("=" * 72)
    print("OME-Zarr store")
    print(f"  path       : {zarr_root}")
    print(f"  image group: {group_rel or '<root>'}  (driver: {scheme})")
    print(f"  axes       : {', '.join(a['name'] for a in info['axes'])}")
    print(f"  level 0    : shape={level0['shape']} dtype={level0['dtype']}")
    print(f"  pyramid    : {len(info['levels'])} levels ({widths} px wide)")
    for channel in info["channels"]:
        source_note = "sampled" if channel.get("autoranged") else "omero window"
        print(f"  channel    : {channel['label']:<14} display range "
              f"{channel['start']:.0f} - {channel['end']:.0f} ({source_note})")
    print()
    print(f"Serving on {args.bind}:{args.port} (pid {os.getpid()})")
    print()
    print("STEP 1 - on your laptop, open the tunnel:")
    print(f"  ssh -N -L {args.port}:127.0.0.1:{args.port} {host}")
    print()
    print("STEP 2 - with the tunnel open, paste this into your browser:")
    print(f"  {viewer_url}")
    print()
    print("The front-end is served from this port too, so the browser needs no")
    print("internet access. Press Ctrl-C here to stop.")
    print("=" * 72)
    sys.stdout.flush()

    if args.self_test:
        passed = self_test(base_url, viewer_url, group_rel, info)
        ng_server.stop()
        return 0 if passed else 1

    stop = threading.Event()

    def handle_signal(signum, _frame):
        print(f"\nreceived signal {signum}, shutting down", flush=True)
        stop.set()

    signal.signal(signal.SIGINT, handle_signal)
    signal.signal(signal.SIGTERM, handle_signal)

    try:
        stop.wait()
    finally:
        ng_server.stop()
        print("server stopped", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
