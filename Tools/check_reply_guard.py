"""Verify the shared Apple and Android stale-reply guards without an app build."""
import os
from pathlib import Path
import shutil
import subprocess
import tempfile


def java_command() -> str | None:
    """Prefer JAVA_HOME: single-file source launch needs Java 11+, PATH may hold an older JRE."""
    home = os.environ.get("JAVA_HOME")
    if home:
        candidate = Path(home) / "bin" / ("java.exe" if os.name == "nt" else "java")
        if candidate.is_file():
            return str(candidate)
    return shutil.which("java")


root = Path(__file__).resolve().parents[1]
android = root / "Android/app/src/main/java/app/masal/android"
apple = (root / "Shared/MasalConversation.swift").read_text(encoding="utf-8")
activity = (android / "MasalActivity.java").read_text(encoding="utf-8")
assert apple.count("generation.owns(ticket)") >= 4 and "generation.cancel()" in apple
assert "let action = allowDeviceAction ? reply.action : nil" in apple
assert activity.count("turns.owns(ticket)") >= 5 and "turns.cancel()" in activity
assert "request != q" in activity and "output != current" in activity
with tempfile.TemporaryDirectory() as tmp:
    d = Path(tmp)
    source = (android / "ReplyGeneration.java").read_text(encoding="utf-8")
    java = d / "ReplyGuard.java"
    java.write_text("package app.masal.android;\nimport java.util.concurrent.atomic.AtomicLong;\n" + """
final class ReplyGuard {
  public static void main(String[] args) {
    ReplyGeneration guard = new ReplyGeneration();
    long old = guard.next();
    long current = guard.next();
    if (guard.owns(old) || !guard.owns(current)) throw new AssertionError();
    guard.cancel();
    if (guard.owns(current) || !guard.owns(guard.next())) throw new AssertionError();
  }
}
""" + source[source.index("final class ReplyGeneration"):], encoding="utf-8")
    java_bin = java_command()
    if java_bin:
        subprocess.run([java_bin, "-Dfile.encoding=UTF-8", str(java)], check=True)
        print("Android generation: late and background replies rejected")
    else:
        print("Android runtime skipped: java unavailable")
    if shutil.which("swift"):
        f = d / "ReplyGuard.swift"
        f.write_text((root / "Shared/ReplyGeneration.swift").read_text(encoding="utf-8") + """
@MainActor func verify() {
    let guardValue = MasalReplyGeneration()
    let old = guardValue.next()
    let current = guardValue.next()
    precondition(!guardValue.owns(old) && guardValue.owns(current))
    guardValue.cancel()
    precondition(!guardValue.owns(current) && guardValue.owns(guardValue.next()))
}
await verify()
""", encoding="utf-8")
        subprocess.run(["swift", str(f)], check=True)
        print("Apple generation: late and background replies rejected")
    else:
        print("Apple source guards checked; Swift runtime unavailable")
