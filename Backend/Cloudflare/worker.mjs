import { configForRelay } from "./relayQuota.mjs";

const BODY_LIMIT = 16_384;
const MAX_TEXT = 1_600;
const CLAUDE_URL = "https://api.anthropic.com/v1/messages";
const POLICY = "MASAL adında Türkçe sesli asistansın. İlk satıra yalnız MIMIK:nötr, MIMIK:neşeli, MIMIK:empatik, MIMIK:ciddi veya MIMIK:şaşkın yaz. Sonraki satırlarda kısa, doğal, seslendirilebilir yanıt ver. Markdown ve araç çağrısı kullanma.";

const reject = (status, error) => Response.json({ error }, {
  status, headers: { "Cache-Control": "no-store" },
});

async function authorized(header, expected) {
  if (!header?.startsWith("Bearer ") || !expected || !/^[!-~]{32,128}$/.test(expected)) return false;
  const actual = header.slice(7);
  if (actual.length !== expected.length) return false;
  const encode = new TextEncoder();
  const digest = async x => new Uint8Array(await crypto.subtle.digest("SHA-256", encode.encode(x)));
  const [a, b] = await Promise.all([digest(actual), digest(expected)]);
  let diff = 0;
  for (let i = 0; i < a.length; i++) diff |= a[i] ^ b[i];
  return diff === 0;
}

async function readText(request) {
  if (!request.body) throw new Error("body");
  const reader = request.body.getReader();
  const decoder = new TextDecoder("utf-8", { fatal: true });
  let size = 0, raw = "";
  try {
    for (;;) {
      const { done, value } = await reader.read();
      if (done) break;
      size += value.byteLength;
      if (size > BODY_LIMIT) throw new Error("body limit");
      raw += decoder.decode(value, { stream: true });
    }
    const data = JSON.parse(raw + decoder.decode());
    if (!data || Object.keys(data).length !== 1 || typeof data.text !== "string") throw new Error("schema");
    const text = data.text.trim();
    if (!text || text.length > MAX_TEXT) throw new Error("text limit");
    return text;
  } catch (e) {
    await reader.cancel().catch(() => {});
    throw e;
  } finally { reader.releaseLock(); }
}

export async function serve(request, env, provider = fetch) {
  const url = new URL(request.url);
  if (url.pathname !== "/v2/reply" || url.search || request.method !== "POST") return reject(404, "not_found");
  if (!(await authorized(request.headers.get("Authorization"), env.MASAL_DEVICE_TOKEN))) return reject(401, "unauthorized");
  if (!/^application\/json(?:\s*;|$)/i.test(request.headers.get("Content-Type") ?? "")) return reject(415, "expected_json");
  if (!env.ANTHROPIC_API_KEY || !/^claude-[A-Za-z0-9.-]{3,100}$/.test(env.MASAL_CLAUDE_MODEL ?? "")) {
    return reject(503, "not_configured");
  }
  let text;
  try { text = await readText(request); }
  catch { return reject(400, "invalid_text"); }
  if (request.signal.aborted) return reject(408, "request_cancelled");
  try {
    const quota = env.MASAL_RELAY_QUOTA.getByName("masal-claude-workspace");
    const reserved = await quota.reserve(configForRelay(env));
    if (reserved === "rate" || reserved === "budget") return reject(429, "relay_" + reserved);
    if (reserved !== "ok") return reject(503, "quota_unavailable");
  } catch {
    return reject(503, "quota_unavailable");
  }
  // No refunds on ambiguous network/provider failure; do not overspend on retries.
  if (request.signal.aborted) return reject(408, "request_cancelled");
  let upstream;
  try {
    upstream = await provider(CLAUDE_URL, {
      method: "POST", redirect: "error", signal: request.signal,
      headers: {
        "x-api-key": env.ANTHROPIC_API_KEY, "anthropic-version": "2023-06-01",
        "Content-Type": "application/json", "Accept": "text/event-stream",
      },
      body: JSON.stringify({
        model: env.MASAL_CLAUDE_MODEL, max_tokens: 240, stream: true,
        system: POLICY, messages: [{ role: "user", content: text }],
      }),
    });
    if (!upstream.ok || !upstream.body ||
        !/^text\/event-stream(?:\s*;|$)/i.test(upstream.headers.get("Content-Type") ?? "")) {
      await upstream.body?.cancel().catch(() => {});
      return reject(upstream.status === 429 ? 429 : 502, "provider_unavailable");
    }
    return new Response(upstream.body, {
      headers: { "Content-Type": "text/event-stream; charset=utf-8", "Cache-Control": "no-store" },
    });
  } catch {
    return reject(502, "provider_unavailable");
  }
}
export default { fetch(request, env) { return serve(request, env); } };
