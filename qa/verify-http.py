"""Offline static fixture smoke test."""
from http.client import HTTPConnection
from urllib.parse import urlsplit
from local_site import local_site

with local_site() as base:
    url = urlsplit(base)
    def request(path, method='GET'):
        conn = HTTPConnection(url.hostname, url.port, timeout=5)
        try:
            conn.request(method, path)
            res = conn.getresponse()
            return res.status, {k.lower(): v for k, v in res.getheaders()}, res.read()
        finally:
            conn.close()
    for path in ['/', '/privacy', '/terms', '/styles.css', '/assets/favicon.svg', '/assets/winter-support-illustration.webp', '/robots.txt']:
        status, headers, body = request(path)
        assert status == 200 and body, (path, status)
        assert "default-src 'self'" in headers['content-security-policy'], (path, headers)
        assert request(path, 'HEAD')[2] == b'', path
        print('PASS fixture HTTP 200 + HEAD', path)
    for old, new in [('/index.html', '/'), ('/privacy.html', '/privacy'), ('/terms.html', '/terms')]:
        status, headers, body = request(old)
        assert status == 308 and headers['location'] == new and not body
        print('PASS fixture canonical redirect', old, new)
    for path in ['/missing', '/assets/missing.svg', '/_headers', '/_routes.json', '/qa/verify-api.mjs']:
        status, headers, body = request(path)
        assert status == 404 and b'<meta name="robots" content="noindex">' in body
        print('PASS fixture HTTP 404', path)
