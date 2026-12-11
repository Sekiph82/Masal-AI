import assert from "node:assert/strict";
import { test } from "node:test";
import { serve } from "./worker.mjs";
const token = "x".repeat(40);
const env = { MASAL_DEVICE_TOKEN: token, ANTHROPIC_API_KEY: "test-key", MASAL_CLAUDE_MODEL: "claude-test",
  MASAL_MAX_PER_MINUTE: "4", MASAL_MONTHLY_RESERVE_MICROS: "5000", MASAL_PER_TURN_RESERVE_MICROS: "100",
  MASAL_RELAY_QUOTA: { getByName: () => ({ reserve: async () => "ok" }) },
};
const req = (body, key = token, signal) => new Request("https://masal.invalid/v2/reply", {
  method: "POST", headers: { Authorization: "Bearer " + key, "Content-Type": "application/json" },
  body: JSON.stringify(body), signal,
});
test("only transcribed Turkish text is sent; response streams before it finishes", async () => {
  let emitter;
  const response = await serve(req({ text: "Bugün nasılsın?" }), env, async (url, options) => {
    assert.equal(url, "https://api.anthropic.com/v1/messages");
    const body = JSON.parse(options.body);
    assert.deepEqual(body.messages, [{ role: "user", content: "Bugün nasılsın?" }]);
    assert.ok(body.stream);
    assert.equal(options.redirect, "error");
    return new Response(new ReadableStream({ start(controller) { emitter = controller; } }),
      { headers: { "Content-Type": "text/event-stream" } });
  });
  const reader = response.body.getReader();
  emitter.enqueue(new TextEncoder().encode("data: first\n\n"));
  assert.equal(new TextDecoder().decode((await reader.read()).value), "data: first\n\n");
  emitter.close();
  assert.equal((await reader.read()).done, true);
});
test("rejects invalid authentication, large bodies, audio payloads, and missing configuration before upstream", async () => {
  const fail = () => assert.fail("unexpected provider request");
  for (const [request, config, status] of [
    [req({ text: "tamam" }, "y".repeat(40)), env, 401],
    [req({ text: "x".repeat(18_000) }), env, 400],
    [req({ audio_wav: "abc", text: "tamam" }), env, 400],
    [req({ text: "   " }), env, 400],
    [req({ text: "tamam" }), {}, 401],
    [req({ text: "tamam" }), { MASAL_DEVICE_TOKEN: token }, 503],
  ]) {
    assert.equal((await serve(request, config, fail)).status, status);
  }
});
test("does not expose provider error bodies or retry", async () => {
  let calls = 0;
  const resp = await serve(req({ text: "tamam" }), env, async () => {
    calls++;
    return new Response("internal detail", { status: 429 });
  });
  assert.equal(calls, 1);
  assert.equal(resp.status, 429);
  assert.deepEqual(await resp.json(), { error: "provider_unavailable" });
});

test("missing, exhausted, or failing quota never reaches Claude", async () => {
  const fail = () => assert.fail("unexpected provider request");
  for (const [override, status] of [
    [{ MASAL_RELAY_QUOTA: undefined }, 503],
    [{ MASAL_PER_TURN_RESERVE_MICROS: undefined }, 503],
    [{ MASAL_RELAY_QUOTA: { getByName: () => ({ reserve: async () => "budget" }) } }, 429],
    [{ MASAL_RELAY_QUOTA: { getByName: () => ({ reserve: async () => "rate" }) } }, 429],
    [{ MASAL_RELAY_QUOTA: { getByName: () => ({ reserve: async () => { throw Error(); } }) } }, 503],
  ]) {
    assert.equal((await serve(req({ text: "tamam" }), { ...env, ...override }, fail)).status, status);
  }
});
test("request cancelled during reservation never reaches Claude", async () => {
  const controller = new AbortController();
  const quota = { getByName: () => ({ reserve: async () => {
    controller.abort(); return "ok";
  } }) };
  const out = await serve(req({ text: "tamam" }, token, controller.signal), { ...env, MASAL_RELAY_QUOTA: quota },
    () => assert.fail("unexpected provider request"));
  assert.equal(out.status, 408);
});
