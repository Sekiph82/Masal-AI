// One ledger per dedicated MASAL Claude workspace. This reserves configured
// worst-case microdollars; only Claude's workspace cap limits actual invoices.
export function reserveRelay(storage, limits, at = Date.now()) {
  const { maxPerMinute, monthlyMicros, perTurnMicros } = limits;
  if (![maxPerMinute, monthlyMicros, perTurnMicros, at].every(Number.isSafeInteger)
      || maxPerMinute < 1 || monthlyMicros < 1 || perTurnMicros < 1 || at < 0) {
    throw new Error("invalid quota configuration");
  }
  const month = new Date(at).toISOString().slice(0, 7);
  const minute = Math.floor(at / 60_000);
  return storage.transactionSync(() => {
    const sql = storage.sql;
    sql.exec(`CREATE TABLE IF NOT EXISTS quota(
      id INTEGER PRIMARY KEY, month TEXT NOT NULL,
      minute INTEGER NOT NULL, calls INTEGER NOT NULL, used INTEGER NOT NULL)`);
    const row = sql.exec("SELECT month, minute, calls, used FROM quota WHERE id = 1").toArray()[0];
    if (row && (row.month > month || row.minute > minute)) {
      throw new Error("quota clock regressed");
    }
    const calls = row?.minute === minute ? row.calls : 0;
    const used = row?.month === month ? row.used : 0;
    if (calls >= maxPerMinute) return "rate";
    if (used > monthlyMicros - perTurnMicros) return "budget";
    sql.exec(`INSERT INTO quota VALUES (1, ?, ?, ?, ?)
      ON CONFLICT(id) DO UPDATE SET month=excluded.month, minute=excluded.minute,
      calls=excluded.calls, used=excluded.used`, month, minute, calls + 1, used + perTurnMicros);
    return "ok";
  });
}

function configInt(raw) {
  if (typeof raw !== "string" || !/^[1-9][0-9]{0,14}$/.test(raw)) throw new Error("invalid quota");
  return Number(raw);
}

export function configForRelay(env) {
  return {
    maxPerMinute: configInt(env.MASAL_MAX_PER_MINUTE),
    monthlyMicros: configInt(env.MASAL_MONTHLY_RESERVE_MICROS),
    perTurnMicros: configInt(env.MASAL_PER_TURN_RESERVE_MICROS),
  };
}
