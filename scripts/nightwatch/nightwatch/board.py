"""Assemble one board snapshot. This is the only module that calls the others."""

from __future__ import annotations

import os
import socket
import time
from concurrent.futures import ThreadPoolExecutor

from . import collect, rules
from .model import ALARM_LANES, LANES


def sweep(with_pr: bool = False, with_panes: bool = True) -> dict:
    """Read the machine once and return a fully decided board.

    The return value is plain JSON-able data, so the renderer, the CLI and the
    HTTP server all consume the same snapshot and cannot disagree.
    """
    t0 = time.time()
    sessions = collect.read_registry()

    prompts = collect.read_last_prompts()
    open_asks = collect.read_open_asks()
    jobs = collect.read_slurm()
    collect.attribute_jobs(sessions, jobs)

    for s in sessions:
        s.task = prompts.get(s.session_id, "")
        s.open_asks = open_asks.get(s.session_id, [])

    # tmux and git are the two slow probes. Run them across sessions at once;
    # each is a short subprocess, so threads are the right tool.
    if sessions:
        with ThreadPoolExecutor(max_workers=min(16, len(sessions) * 2)) as pool:
            if with_panes:
                pane_futs = [pool.submit(collect.read_pane, s) for s in sessions]
            else:
                pane_futs = []
            # Only the sessions the registry calls `waiting` can be peer-stalled,
            # and reading a transcript tail costs an open+seek, so gate it.
            peer_futs = [pool.submit(collect.read_peer_queue, s)
                         for s in sessions if s.status == "waiting"]
            repo_futs = [pool.submit(collect.read_repo, s.cwd, with_pr)
                         for s in sessions]
            for f in pane_futs + peer_futs:
                f.result()
        for s, fut in zip(sessions, repo_futs):
            s.repo = fut.result()

    # Dirt and unpushed commits belong to a working tree, not to an agent.
    # When several sessions run from one checkout, badging each card with the
    # same "7 dirty" states a per-agent fact that is not true.
    #
    # Mark the tree as shared rather than zeroing the counts: writing dirty=0
    # into the emitted snapshot makes the board REPORT a clean tree that is
    # not clean, which is a worse lie than the one it was fixing. The renderer
    # decides what to draw; the data stays true.
    from collections import Counter
    counts = Counter(s.cwd for s in sessions if s.cwd)
    for s in sessions:
        s.repo.shared_tree = counts.get(s.cwd, 0) > 1

    inside_tmux = bool(os.environ.get("TMUX"))
    for s in sessions:
        rules.decide(s, inside_tmux=inside_tmux)

    order = {lane: i for i, lane in enumerate(LANES)}
    sessions.sort(key=lambda s: (order.get(s.lane, 99), -s.status_age_s))

    claimed = {id(j) for s in sessions for j in s.jobs}
    return {
        "generated_at": time.time(),
        "host": socket.gethostname(),
        "sweep_seconds": round(time.time() - t0, 3),
        "lanes": list(LANES),
        "counts": {lane: sum(1 for s in sessions if s.lane == lane) for lane in LANES},
        "alarm": sum(1 for s in sessions if s.lane in ALARM_LANES),
        "unattributed_jobs": [j.__dict__ for j in jobs if id(j) not in claimed],
        "sessions": [s.to_dict() for s in sessions],
    }
