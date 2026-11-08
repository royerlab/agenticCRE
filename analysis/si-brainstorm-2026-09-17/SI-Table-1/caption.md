**Supplementary Table 1 | The AgenticCRE tool registry at a named pin.** At tag
`designbench-approved-run4b` (commit `fcffc69`, 2026-09-09) the six in-process Model
Context Protocol (MCP) server factories register 62 uniquely named tools: discovery 17,
analysis 17, optimization 13, prediction 8, mammalian 4, synthesis 3. Four of them
(`predict_activity`, `filter_celltypes`, `list_celltypes`, `optimize_sequence`, blue)
declare a `model` property in their input schema and call the oracle that argument names;
four Decima-specific tools (`decima_predict`, `decima_filter_tasks`,
`decima_list_celltypes`, `decima_optimize`) are deprecated aliases that forward to them.
The gReLU and mammalian entry points are not deprecated. Each row gives one sentence of
the tool's own description, cut to its field: the first sentence for an ordinary tool, and
for a dispatcher the first sentence that names the oracle or the dispatch.
`data/tool_registry.csv` holds the full text, the source file and line of every
registration, and each tool's risk tier. This is a static registration audit: no server
was launched, no transport was tested and no tool was called. The branch head commit
`84a572a` (2026-10-22) registers 64, adding `write_session_report` and
`read_session_report`, which the synthesis factory imports from `mcp/session_reports.py`.

---

## Build notes (not part of the manuscript caption)

The figure is built by `build.py` from frozen copies of the six server modules, of
`mcp/session_reports.py` at the head, and of `sdk/prompts.py`. Every tool name, count,
deprecation arrow and risk-tier figure is re-derived by AST. Nothing in the figure is
transcribed.

Provenance is checked twice, and the build says which checks ran. Each frozen file is
re-hashed to git's own blob id and compared with `data/PIN.json` on every build. When the
working clone at `github_repos/agenticCRE` is present, the build additionally resolves the
tag to its commit, reads that commit's date, and asks git for the blob id of all 14
recorded paths. Both checks passed on the current render, and the pin line reads "tag,
commit and 14 blobs verified in the repository". On a machine without the clone that line
reads "repository absent at build: blob ids checked against data/PIN.json only", and a
self-test in `build.py` proves that branch can fire.

**Restyled 2026-11-08.** The author's rulings take every sentence out of an SI figure. The
title line, the two subtitle lines, the pin line and the two foot notes are no longer
drawn. `build.py` still derives and asserts all six strings and writes them to
`legend_strings.txt`, which is the file a caption writer quotes. The figure now carries the
six group headers, the 62 tool names, their 62 function texts, and the one-word key
`dispatcher` that defines the accent. The accent marks the four dispatcher names; it used
to run across their whole rows.

Two things the author has to settle. Both used to print on the figure under AUTHOR CHECK
and are now in the legend:

1. **The manuscript gives three registry sizes and none of them is this one.**
   `sections/results.tex` l.26 says 60 tools across six servers. The Fig. 1 caption
   (`results.tex` l.16) and `sections/supplementary.tex` l.21 say thirty-nine across four.
   The LaTeX table at `supplementary.tex` l.17-78 also still lists `coda_predict`,
   `coda_list_celltypes` and `coda_optimize`, which went with CODA/Malinois when it was
   replaced by the gReLU `mpra-gosai` models, and two rows marked `[placeholder]`
   (`motif_scan`, `motif_interpret`), which the source deleted in Apr 2026. Deleting that
   table and replacing it with this figure resolves all three.
2. **Which pin the manuscript cites.** 62 at the tag, 64 at `84a572a`. Both are derived
   here.

**Inclusion width.** The figure is built at the house width of 170 mm, and
`royer_style.sty` sets letter paper with 25 mm margins, so `\textwidth` is 166 mm.
`\includegraphics[width=\textwidth]` would scale the figure to 0.976 and take its 6 pt
type under the 6 pt floor. Include it at its built size, or in a `\begin{adjustwidth}`.
The figure is 165.0 mm tall, which leaves about 64 mm for the caption on the page. The
caption now has to carry the method sentence and the limits that used to print at the
foot, so it needs that room.

`DRAFT_NOTES` in `build.py` no longer puts anything on the figure. It decides whether the
AUTHOR CHECK string reaches `legend_strings.txt`. Set it `False` once 1 and 2 are settled.
