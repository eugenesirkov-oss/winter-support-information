import assert from 'node:assert/strict';
import { onRequest } from '../functions/api/lead.js';

const env = { TELEGRAM_BOT_TOKEN: '123456:TEST_TOKEN_NOT_REAL', TELEGRAM_CHAT_ID: '-1005782082064' };
const originalFetch = globalThis.fetch;

try {
  // 1. OPTIONS -> 204
  {
    const res = await onRequest({ request: new Request('https://example.invalid/api/lead', { method: 'OPTIONS' }), env });
    assert.equal(res.status, 204);
    console.log('PASS OPTIONS 204');
  }

  // 2. GET -> 405
  {
    const res = await onRequest({ request: new Request('https://example.invalid/api/lead', { method: 'GET' }), env });
    assert.equal(res.status, 405);
    console.log('PASS GET 405');
  }

  // 3. Invalid phone -> 400
  {
    const req = new Request('https://example.invalid/api/lead', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ full_name: 'Иван Иванов', phone: '12345' })
    });
    const res = await onRequest({ request: req, env });
    assert.equal(res.status, 400);
    console.log('PASS invalid phone 400');
  }

  // 4. Honeypot filled -> 200 without calling Telegram API
  {
    let called = false;
    globalThis.fetch = async () => { called = true; throw new Error('Should not call fetch'); };
    const req = new Request('https://example.invalid/api/lead', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ full_name: 'Bot', phone: '+380633670060', website: 'spam.example' })
    });
    const res = await onRequest({ request: req, env });
    assert.equal(res.status, 200);
    assert.equal(called, false);
    console.log('PASS honeypot 200 (no Telegram call)');
  }

  // 5. Missing explicit consent -> 400 without calling Telegram API
  {
    let called = false;
    globalThis.fetch = async () => { called = true; throw new Error('Should not call fetch'); };
    const req = new Request('https://example.invalid/api/lead', {
      method: 'POST', headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ full_name: 'Тест', phone: '+380633670060' })
    });
    const res = await onRequest({ request: req, env });
    assert.equal(res.status, 400);
    assert.equal(called, false);
    console.log('PASS missing consent 400');
  }

  // 6. Missing credentials -> 503, no source-code token fallback
  {
    const req = new Request('https://example.invalid/api/lead', {
      method: 'POST', headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ full_name: 'Тест', phone: '+380633670060', consent: true })
    });
    const res = await onRequest({ request: req, env: {} });
    assert.equal(res.status, 503);
    console.log('PASS missing Telegram credentials 503');
  }

  // 7. Valid lead -> calls Telegram Bot API & returns bot_url + tg_app_url
  {
    let sentBody = null;
    let sentUrl = '';
    globalThis.fetch = async (url, init) => {
      sentUrl = String(url);
      sentBody = JSON.parse(init.body);
      return new Response(JSON.stringify({ ok: true }), { status: 200 });
    };
    const req = new Request('https://example.invalid/api/lead', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', 'user-agent': 'QA-Agent' },
      body: JSON.stringify({ full_name: 'Петров Пётр', phone: '+380633670060', consent: true, page_url: 'https://example.invalid/' })
    });
    const res = await onRequest({ request: req, env });
    assert.equal(res.status, 200);
    const data = await res.json();
    assert.equal(data.ok, true);
    assert.equal(data.bot_url, 'https://t.me/actedua_bot');
    assert.equal(data.tg_app_url, 'tg://resolve?domain=actedua_bot');
    assert.ok(sentUrl.includes('/sendMessage'));
    assert.equal(sentBody.chat_id, '-1005782082064');
    assert.ok(sentBody.text.includes('Петров Пётр'));
    assert.ok(sentBody.text.includes('+380633670060'));
    console.log('PASS valid lead -> Telegram sendMessage + redirect URLs');
  }
} finally {
  globalThis.fetch = originalFetch;
}
