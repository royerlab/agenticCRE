"""Derive the two summary CSVs from the raw per-head predictions.

Reads panel_contrast.json and panel_starts.json from the outputs directory
given as argv[1], and writes the CSVs beside it in the analysis theme.

The head panels come from the checkpoint's own obs table. Nothing here
assumes an index range.
"""
import json, csv, os, sys, pathlib
import numpy as np, anndata as ad

H = os.environ.get("DECIMA_H5AD") or sys.exit(
    "set DECIMA_H5AD to the checkpoint's data_out_*.h5ad before running")
OUT = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else ".")
SEQ = OUT.parent / "sequences"
a = ad.read_h5ad(H, backed="r"); obs = a.obs
TP, LAB = "timepoint", "zebrafish_anatomy_ontology_class_fine"
stages = ("14hpf", "24hpf")
panel = {}
for s in stages:
    m = np.where(obs[TP].astype(str).values == s)[0]
    labs = obs[LAB].astype(str).values[m]
    noto = [i for i, l in zip(m, labs) if l == "notochord"]
    assert len(noto) == 1, (s, noto)
    panel[s] = {"idx": m, "labels": labs, "noto": noto[0]}
    print(f"{s}: {len(m)} heads, idx {m.min()}-{m.max()}, notochord at {noto[0]}")

def load(p):
    return {(r["name"], r["stage"]): r for r in json.load(open(p))}

designs, starts = load(OUT / "panel_contrast.json"), load(OUT / "panel_starts.json")

def profile(row, s):
    pr = np.asarray(row["predictions"], dtype=float)
    p = panel[s]; sub = pr[p["idx"]]
    ti = list(p["idx"]).index(p["noto"])
    t = sub[ti]
    off = np.delete(sub, ti); offlab = np.delete(p["labels"], ti)
    o = int(np.argmax(off))
    return dict(target=t, bg_mean=float(off.mean()), off_max=float(off.max()),
                off_label=offlab[o], ratio_max=float(off.max() / t),
                n=len(sub), order=list(np.argsort(-off)), offlab=offlab)

with open(OUT.parent / "ratio_max_by_panel.csv", "w", newline="") as f:
    w = csv.writer(f); w.writerow(
        ["design", "panel", "n_heads", "target_mean", "background_mean",
         "top_offtarget_label", "top_offtarget_score", "ratio_max"])
    for (n, s), r in sorted(designs.items()):
        d = profile(r, s)
        w.writerow([n, s, d["n"], f"{d['target']:.4f}", f"{d['bg_mean']:.4f}",
                    d["off_label"], f"{d['off_max']:.4f}", f"{d['ratio_max']:.4f}"])
        if n == "loop6_design3_edits90" and s == "24hpf":
            print(f"GATE target {d['target']:.4f} (ref 8.3095)  ratio_max {d['ratio_max']:.4f} (ref 1.1815)")

print((OUT.parent / "ratio_max_by_panel.csv").read_text())

def fasta(p):
    d, n = {}, None
    for ln in open(p):
        ln = ln.strip()
        if ln.startswith(">"): n = ln[1:].split()[0]
        elif ln and n: d[n] = ln
    return d

D, S = fasta(SEQ / "panel_designs.fasta"), fasta(SEQ / "panel_starts.fasta")
ham = lambda a, b: sum(x != y for x, y in zip(a, b))
pair = {}
for dn, ds in D.items():
    best = min(S, key=lambda sn: ham(ds, S[sn]))
    pair[dn] = (best, ham(ds, S[best]))
    others = sorted(ham(ds, S[s]) for s in S if s != best)
    print(f"{dn:26s} -> {best:14s} hamming {pair[dn][1]:3d}  next closest {others[0]}")

with open(OUT.parent / "start_vs_design.csv", "w", newline="") as f:
    w = csv.writer(f); w.writerow(
        ["design", "start", "edits", "panel", "start_target", "design_target", "target_lift_x",
         "design_top_offtarget", "its_rank_in_the_start", "start_top_offtarget"])
    for dn, (sn, h) in sorted(pair.items()):
        for s in stages:
            dd, sd = profile(designs[(dn, s)], s), profile(starts[(sn, s)], s)
            rank = list(sd["offlab"][sd["order"]]).index(dd["off_label"]) + 1
            w.writerow([dn, sn, h, s, f"{sd['target']:.4f}", f"{dd['target']:.4f}",
                        f"{dd['target']/sd['target']:.2f}", dd["off_label"], rank,
                        sd["offlab"][sd["order"][0]]])
print((OUT.parent / "start_vs_design.csv").read_text())
