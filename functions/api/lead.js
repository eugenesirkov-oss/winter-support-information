const JSON_HEADERS = {
  "Content-Type": "application/json; charset=utf-8",
  "Cache-Control": "no-store",
  "X-Content-Type-Options": "nosniff",
  "X-Frame-Options": "DENY",
  "X-Robots-Tag": "noindex, nofollow",
  "Referrer-Policy": "no-referrer"
};

const BOT_WEB_URL = "https://t.me/actedua_bot";
const BOT_APP_URL = "tg://resolve?domain=actedua_bot";

function jsonResponse(body, status = 200) {
  return new Response(JSON.stringify(body), { status, headers: JSON_HEADERS });
}

function sanitizeText(value, maxLen) {
  if (typeof value !== "string") return "";
  return value.replace(/[\u0000-\u001F\u007F]/g, " ").replace(/\s+/g, " ").trim().slice(0, maxLen);
}

function escapeHtml(text) {
  return text.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;");
}

function normalizePhone(raw) {
  const digits = String(raw || "").replace(/[^\d+]/g, "");
  if (/^\+?380\d{9}$/.test(digits)) return digits.startsWith("+") ? digits : "+" + digits;
  const onlyDigits = digits.replace(/\D/g, "");
  if (/^0\d{9}$/.test(onlyDigits)) return "+38" + onlyDigits;
  if (/^380\d{9}$/.test(onlyDigits)) return "+" + onlyDigits;
  return "";
}

function formatKyivDate(date) {
  const parts = new Intl.DateTimeFormat("uk-UA", {
    timeZone: "Europe/Kyiv", day: "2-digit", month: "2-digit", year: "numeric",
    hour: "2-digit", minute: "2-digit", hour12: false
  }).formatToParts(date);
  const map = {};
  for (const part of parts) if (part.type !== "literal") map[part.type] = part.value;
  return `${map.day}.${map.month}.${map.year} о ${map.hour}:${map.minute}`;
}

export async function onRequest(context) {
  const { request, env } = context;
  const method = (request.method || "").toUpperCase();

  if (method === "OPTIONS") return new Response(null, { status: 204, headers: JSON_HEADERS });
  if (method !== "POST") return jsonResponse({ ok: false, error: "Method not allowed" }, 405);

  const rawLen = Number(request.headers.get("content-length") || "0");
  if (rawLen > 16384) return jsonResponse({ ok: false, error: "Payload too large" }, 413);

  let payload;
  try { payload = await request.json(); }
  catch { return jsonResponse({ ok: false, error: "Invalid JSON body" }, 400); }

  // Honeypot: return a neutral success response without forwarding spam.
  const hp = sanitizeText(payload.website || payload.company || "", 120);
  if (hp) return jsonResponse({ ok: true, bot_url: BOT_WEB_URL, tg_app_url: BOT_APP_URL });

  const fullName = sanitizeText(payload.full_name || payload.name || "", 120);
  const phone = normalizePhone(payload.phone || "");
  if (fullName.length < 2) return jsonResponse({ ok: false, error: "Вкажіть коректне ім'я та прізвище." }, 400);
  if (!phone) return jsonResponse({ ok: false, error: "Вкажіть коректний номер телефону (+380XXXXXXXXX)." }, 400);
  if (payload.consent !== true) return jsonResponse({ ok: false, error: "Потрібна згода на передачу контактних даних." }, 400);

  // Secrets must be set in Cloudflare Pages; no credentials are stored in source code.
  const botToken = env && env.TELEGRAM_BOT_TOKEN;
  const chatId = env && env.TELEGRAM_CHAT_ID;
  if (!botToken || !chatId) {
    return jsonResponse({ ok: false, error: "Сервіс тимчасово не налаштований. Спробуйте пізніше." }, 503);
  }

  let campaignId = sanitizeText(payload.campaign_id || payload.utm_campaign || "", 100);
  let adId = sanitizeText(payload.ad_id || payload.utm_content || "", 100);
  if ((!campaignId || !adId) && typeof payload.page_url === "string" && payload.page_url.includes("?")) {
    try {
      const url = new URL(payload.page_url);
      if (!campaignId) campaignId = sanitizeText(url.searchParams.get("campaign_id") || url.searchParams.get("utm_campaign") || url.searchParams.get("campaign") || "", 100);
      if (!adId) adId = sanitizeText(url.searchParams.get("ad_id") || url.searchParams.get("utm_content") || url.searchParams.get("ad") || "", 100);
    } catch { /* Ignore invalid attribution URL. */ }
  }

  const enteredAt = formatKyivDate(new Date());
  const message = [
    "📩 <b>Новий інформаційний запит</b>",
    `👤 ${escapeHtml(fullName)}`,
    `☎️ ${escapeHtml(phone)}`,
    `🕒 ${escapeHtml(enteredAt)}`,
    `📣 <tg-spoiler>Кампанія: ${escapeHtml(campaignId || "—")}</tg-spoiler>`,
    `🧾 <tg-spoiler>Оголошення: ${escapeHtml(adId || "—")}</tg-spoiler>`
  ].join("\n");

  let telegramResponse;
  try {
    telegramResponse = await fetch(`https://api.telegram.org/bot${botToken}/sendMessage`, {
      method: "POST",
      headers: { "Content-Type": "application/json; charset=utf-8" },
      body: JSON.stringify({ chat_id: chatId, text: message, parse_mode: "HTML", disable_web_page_preview: true })
    });
  } catch {
    return jsonResponse({ ok: false, error: "Не вдалося з'єднатися із сервісом повідомлень." }, 502);
  }

  if (!telegramResponse.ok) {
    return jsonResponse({ ok: false, error: "Не вдалося доставити запит. Перевірте налаштування Telegram." }, 502);
  }

  return jsonResponse({ ok: true, bot_url: BOT_WEB_URL, tg_app_url: BOT_APP_URL });
}
