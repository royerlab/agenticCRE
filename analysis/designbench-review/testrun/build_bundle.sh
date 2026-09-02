#!/usr/bin/env bash
# Build the folder that goes to reviewers: the instrument + the instructions.
# dist/ is gitignored (the page is 11.8 MB and reproducible), so rebuild it here.
set -eu
cd "$(dirname "$0")/.."
mkdir -p testrun/dist
python3 make_review_v2.py >/dev/null          # fails loudly if the page lost its content
cp designbench-review-v2.html testrun/dist/
python3 - <<'PY'
import io
frag = io.open('testrun/REVIEWER-INSTRUCTIONS.html', encoding='utf-8').read()
# The tracked source is artifact-shaped (no document wrapper). A file someone
# downloads should be a real document, so wrap it here rather than keeping two copies.
head, body = frag.split('<div class="wrap">', 1)
doc = (
    '<!doctype html>\n<html lang="en">\n<head>\n<meta charset="utf-8">\n'
    '<meta name="viewport" content="width=device-width,initial-scale=1">\n'
    + head.rstrip() + '\n</head>\n<body>\n<div class="wrap">' + body.rstrip()
    + '\n</body>\n</html>\n')
# The topbar link is relative to the PAGE, so the file has to sit beside the page
# as well as in the bundle -- otherwise the link is dead everywhere the page is
# served from the review directory, which is where it is tested.
for _p in ('INSTRUCTIONS.html', 'testrun/dist/INSTRUCTIONS.html'):
    io.open(_p, 'w', encoding='utf-8').write(doc)
PY
# A guard that exists and is not invoked is indistinguishable from no guard.
# The stale-copy misread has happened three times; each time check_served.sh
# would have caught it and each time nobody ran it. So the bundle runs it.
# Exit 2 (server unreachable) is not a failure here -- building a bundle does
# not require a server -- but drift, exit 1, stops the bundle.
"$(dirname "$0")/check_served.sh" || {
  rc=$?
  if [ $rc -eq 1 ]; then
    echo "REFUSING to declare the bundle ready: the copies disagree (above)." >&2
    exit 1
  fi
}

echo "Bundle ready — send this folder to reviewers:"
ls -la testrun/dist/*.html | awk '{printf "  %10s  %s\n", $5, $9}'
echo "  build: $(grep -oE '"build":"[^"]*"' testrun/dist/designbench-review-v2.html | head -1)"
echo "  md5:   $(md5sum testrun/dist/designbench-review-v2.html | cut -c1-32)"
