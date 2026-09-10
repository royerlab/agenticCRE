#!/usr/bin/env bash
# Serve the review page with caching OFF, and print one link per reviewer slot.
#
# python3 -m http.server sends Last-Modified and no Cache-Control, so a browser
# applies heuristic freshness and serves a stale copy WITHOUT revalidating. On a
# 15 MB page that is very sticky: several rounds of "the change is not there"
# were this, not the build. no-store removes the whole class of confusion.
set -u
PORT="${1:-8903}"
cd "$(dirname "$0")/.."
HOST="$(hostname -f 2>/dev/null || hostname)"
python3 - "$PORT" <<'PY' &
import sys
import socketserver
from http.server import SimpleHTTPRequestHandler, HTTPServer

# ThreadingHTTPServer is 3.7+; the system python3 here is 3.6.
class Threaded(socketserver.ThreadingMixIn, HTTPServer):
    daemon_threads = True

class NoCache(SimpleHTTPRequestHandler):
    def end_headers(self):
        self.send_header("Cache-Control", "no-store, must-revalidate")
        self.send_header("Pragma", "no-cache")
        self.send_header("Expires", "0")
        SimpleHTTPRequestHandler.end_headers(self)

    def log_message(self, *a):
        pass

port = int(sys.argv[1])
Threaded(("", port), NoCache).serve_forever()
PY
sleep 1
echo "Serving on port $PORT (pid $!), caching disabled. Links, one per reviewer:"
for r in R1 R2 R3 R4 R5 R6 R7; do
  echo "  $r  http://$HOST:$PORT/designbench-review-v2.html?rv=$r"
done
echo
echo "?rv= locks the slot and hides the picker, so nobody grades as someone else."
