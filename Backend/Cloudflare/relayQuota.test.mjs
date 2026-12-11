import assert from "node:assert/strict";
import { DatabaseSync } from "node:sqlite";
import { test } from "node:test";
import { reserveRelay } from "./relayQuota.mjs";

function storage() {
  const db = new DatabaseSync(":memory:");
  return {
    sql: { exec: (statement, ...params) => {
      const rows = db.prepare(statement).all(...params);
      return { toArray: () => rows };
    } },
    transactionSync(run) {
      db.exec("BEGIN IMMEDIATE");
      try { const result = run(); db.exec("COMMIT"); return result; }
      catch (error) { db.exec("ROLLBACK"); throw error; }
    },
  };
}

test("persistent quota admits only the allowed reservations and resets on UTC boundaries", async () => {
  const store = storage();
  const limits = { maxPerMinute: 2, monthlyMicros: 300, perTurnMicros: 100 };
  const t = Date.UTC(2026, 11, 31, 23, 58);
  const results = await Promise.all(Array.from({ length: 8 }, () =>
    Promise.resolve().then(() => reserveRelay(store, limits, t))));
  assert.deepEqual(results, ["ok", "ok", "rate", "rate", "rate", "rate", "rate", "rate"]);
  assert.equal(reserveRelay(store, limits, t + 60_000), "ok");
  assert.equal(reserveRelay(store, limits, t + 60_000), "budget");
  assert.equal(reserveRelay(store, limits, t + 120_000), "ok");
  assert.throws(() => reserveRelay(store, limits, t), /clock regressed/);
});
