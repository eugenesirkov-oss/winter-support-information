"""Small offline static fixture; NOT a Cloudflare emulator or production server."""
from contextlib import contextmanager
from fnmatch import fnmatch
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Thread
from urllib.parse import urlsplit
import mimetypes

PUBLIC = Path(__file__).resolve().parents[1] / 'public'
# Explicit whitelist: no exposure of private project source or path traversal.
ROUTES = {
    '/': 'index.html',
    '/privacy': 'privacy.html',
    '/terms': 'terms.html',
    '/styles.css': 'styles.css',
    '/assets/favicon.svg': 'assets/favicon.svg',
    '/assets/winter-support-illustration.webp': 'assets/winter-support-illustration.webp',
    '/assets/winter-support-illustration-original.png': 'assets/winter-support-illustration-original.png',
    '/robots.txt': 'robots.txt',
}
REDIRECTS = {'/index.html': '/', '/privacy.html': '/privacy', '/terms.html': '/terms'}

def headers_for(path):
    rules = {}
    active = False
    for raw in (PUBLIC / '_headers').read_text(encoding='utf-8').splitlines():
        if not raw.strip() or raw.lstrip().startswith('#'):
            continue
        if not raw[0].isspace():
            active = fnmatch(path, raw.strip())
        elif active:
            key, value = raw.strip().split(':', 1)
            if key in rules:
                raise ValueError('Duplicate matched header not modeled: ' + key)
            rules[key] = value.strip()
    return rules

class Handler(BaseHTTPRequestHandler):
    def log_message(self, *_):
        pass

    def do_GET(self):
        self.respond(False)

    def do_HEAD(self):
        self.respond(True)

    def respond(self, head):
        path = urlsplit(self.path).path
        if path in REDIRECTS:
            self.send_response(308)
            self.send_header('Location', REDIRECTS[path])
            self.send_header('Content-Length', '0')
            self.end_headers()
            return
        status = 200 if path in ROUTES else 404
        name = ROUTES.get(path, '404.html')
        payload = (PUBLIC / name).read_bytes()
        self.send_response(status)
        content_type = mimetypes.guess_type(name)[0] or 'application/octet-stream'
        if content_type.startswith('text/'):
            content_type += '; charset=utf-8'
        self.send_header('Content-Type', content_type)
        self.send_header('Content-Length', str(len(payload)))
        for k, v in headers_for('/404.html' if status == 404 else path).items():
            self.send_header(k, v)
        self.end_headers()
        if not head:
            self.wfile.write(payload)

@contextmanager
def local_site():
    server = ThreadingHTTPServer(('127.0.0.1', 0), Handler)
    worker = Thread(target=server.serve_forever, daemon=True)
    worker.start()
    try:
        yield 'http://127.0.0.1:' + str(server.server_port)
    finally:
        server.shutdown()
        worker.join()
        server.server_close()
