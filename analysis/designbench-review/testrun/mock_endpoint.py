#!/usr/bin/env python3
"""A stand-in for the Apps Script Web App, so the POST path can be tested
without deploying anything to Google.

It implements the same contract doPost() does: read JSON from the body, require
build/slot/client_saved_at/rows, append rows to a CSV, answer with JSON. It is
deliberately NOT a reimplementation of the script's logic -- it is the smallest
thing that proves the CLIENT half sends what the server half reads.

  python3 mock_endpoint.py [port]     default 8904
  rows land in testrun/inbox/posted_<slot>.csv
"""
import io, json, csv, os, sys
try:
    from http.server import BaseHTTPRequestHandler, HTTPServer
except ImportError:
    from BaseHTTPServer import BaseHTTPRequestHandler, HTTPServer

HERE = os.path.dirname(os.path.abspath(__file__))
COLS = ['slot', 'name', 'build', 'run', 'item', 'score', 'comment',
        'flag_false_premise', 'quote', 'first_touch', 'last_touch', 'secs_on_item']


class H(BaseHTTPRequestHandler):
    def _json(self, obj, code=200):
        b = json.dumps(obj).encode('utf-8')
        self.send_response(code)
        self.send_header('Content-Type', 'application/json')
        # Apps Script Web Apps answer any origin; mirror that or the browser
        # blocks the response and the client reports a network error.
        self.send_header('Access-Control-Allow-Origin', '*')
        self.send_header('Content-Length', str(len(b)))
        self.end_headers()
        self.wfile.write(b)

    def do_POST(self):
        n = int(self.headers.get('Content-Length') or 0)
        raw = self.rfile.read(n).decode('utf-8', 'replace') if n else ''
        if not raw:
            return self._json({'ok': False, 'error': 'empty_body'})
        try:
            p = json.loads(raw)
        except ValueError as e:
            return self._json({'ok': False, 'error': 'bad_json', 'detail': str(e)})
        missing = [k for k in ('build', 'slot', 'client_saved_at', 'rows') if k not in p]
        if missing:
            return self._json({'ok': False, 'error': 'missing_keys', 'detail': missing})
        rows = p.get('rows') or []
        path = os.path.join(HERE, 'inbox', 'posted_%s.csv' % p['slot'])
        new = not os.path.exists(path)
        with io.open(path, 'a', encoding='utf-8', newline='') as fh:
            w = csv.writer(fh)
            if new:
                w.writerow(COLS)
            for r in rows:
                w.writerow([r.get(c, '') for c in COLS])
        sys.stderr.write('  POST slot=%s rows=%d -> %s\n'
                         % (p['slot'], len(rows), os.path.basename(path)))
        return self._json({'ok': True, 'written': len(rows), 'slot': p['slot']})

    def do_OPTIONS(self):
        self._json({'ok': True})

    def log_message(self, *a):
        pass


if __name__ == '__main__':
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 8904
    sys.stderr.write('mock endpoint on http://localhost:%d\n' % port)
    HTTPServer(('', port), H).serve_forever()
