"""Deterministic local static checks for DRAVONG lead-capture + Telegram landing."""
import json, pathlib, re
from html.parser import HTMLParser

root = pathlib.Path(__file__).resolve().parents[1]
public = root / 'public'

class PageParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.ids = set()
        self.tags = set()
        self.links = []
        self.lang = None
        self.h1_count = 0
        self.has_skip = False
        self.main_focus = False
        self.metas = {}

    def handle_starttag(self, tag, attrs):
        d = dict(attrs)
        self.tags.add(tag)
        if tag == 'html':
            self.lang = d.get('lang')
        if tag == 'main' and d.get('id') == 'main':
            self.main_focus = d.get('tabindex') == '-1'
        if tag == 'h1':
            self.h1_count += 1
        if tag == 'meta' and 'name' in d:
            self.metas[d['name']] = d.get('content', '')
        if 'id' in d:
            assert d['id'] not in self.ids, f"Duplicate id: {d['id']}"
            self.ids.add(d['id'])
        if tag == 'a' and 'skip' in (d.get('class') or '').split():
            self.has_skip = (d.get('href') == '#main')
        for k in ('href', 'src', 'action'):
            if k in d:
                self.links.append(d[k])

for page in sorted(public.glob('*.html')):
    p = PageParser()
    p.feed(page.read_text(encoding='utf-8'))
    assert p.lang == 'uk', f"{page.name}: lang={p.lang}"
    assert p.h1_count == 1, f"{page.name}: h1={p.h1_count}"
    assert p.has_skip and p.main_focus and 'main' in p.ids, f"{page.name}: accessibility markers missing"
    vp = p.metas.get('viewport', '')
    assert 'width=device-width' in vp and 'viewport-fit=cover' in vp, (page.name, vp)
    if page.name == 'index.html':
        assert 'form' in p.tags and 'input' in p.tags and 'script' in p.tags, "index.html missing form/script"
        assert {'lead-form', 'full-name', 'phone', 'consent', 'submit-btn', 'form-status', 'fallback-link'}.issubset(p.ids)
        assert '/assets/winter-support-illustration.webp' in p.links
        assert 'official-info' in p.ids and 'request' in p.ids
    for url in p.links:
        if url.startswith('#'):
            assert url[1:] in p.ids, (page.name, url)
        elif url.startswith('/'):
            local = public / (url.lstrip('/') or 'index.html')
            assert local.is_file() or (not local.suffix and local.with_suffix('.html').is_file()), (page.name, url)
    print(f"PASS {page.name}")

index_text = (public / 'index.html').read_text(encoding='utf-8')
assert 'tg://resolve?domain=' in index_text and 'https://t.me/actedua_bot' in index_text
assert '/api/lead' in index_text

headers = (public / '_headers').read_text(encoding='utf-8')
for needle in ['Strict-Transport-Security:', "connect-src 'self'", "frame-ancestors 'none'", 'X-Content-Type-Options: nosniff']:
    assert needle in headers, f"Missing header rule: {needle}"

routes = json.loads((public / '_routes.json').read_text(encoding='utf-8'))
assert routes == {'version': 1, 'include': ['/api/lead'], 'exclude': []}

lead_js = (root / 'functions/api/lead.js').read_text(encoding='utf-8')
assert 'TELEGRAM_BOT_TOKEN' in lead_js and 'api.telegram.org/bot' in lead_js
assert 'payload.consent !== true' in lead_js
assert 'const DEFAULT_BOT_TOKEN' not in lead_js and 'const botToken = (env' not in lead_js
assert 'https://t.me/actedua_bot' in lead_js and 'tg://resolve?domain=actedua_bot' in lead_js
# Ensure no hardcoded Telegram bot token leaked into source files.
for base in (public, root / 'functions', root / 'qa'):
    for f in sorted(base.rglob('*')):
        if f.is_file() and f.suffix in {'.html', '.css', '.js', '.py', '.md', '.toml'}:
            s = f.read_text(encoding='utf-8')
            assert not re.search(r'\b\d{8,12}:[A-Za-z0-9_-]{20,}', s), f"Possible hardcoded token in {f}"

css = (public / 'styles.css').read_text(encoding='utf-8')
assert css.count('{') == css.count('}'), "Unbalanced CSS braces"
assert '.lead-form' in css and '.phone-group' in css and 'font-size: 1rem' in css
assert (public / 'assets/winter-support-illustration.webp').is_file()
assert (public / 'assets/winter-support-illustration-original.png').is_file()
assert 'Ця сторінка не є сайтом органу державної влади' in index_text

print("PASS all static, security, routing and Telegram-funnel checks")
