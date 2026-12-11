"""Select and track single MASAL work items in the repository's TASKS.md."""
from __future__ import annotations

import argparse
from dataclasses import dataclass
from datetime import date
from pathlib import Path
import re
import sys
import tempfile
import os

STATUSES = ("OPEN", "IN PROGRESS", "DONE", "BLOCKED", "OWNER APPROVAL")
OUTCOMES = ("DONE", "BLOCKED", "OWNER APPROVAL")
TASK = re.compile(r"^#### (MAS-\d{3}) — (.+)$", re.M)
DEFAULT = Path(__file__).resolve().parents[1] / "TASKS.md"


@dataclass(frozen=True)
class Entry:
    id: str
    title: str
    status: str
    deps: tuple[str, ...]
    body: str
    start: int
    end: int


def parse(doc: str) -> dict[str, Entry]:
    result = {}
    headings = list(TASK.finditer(doc))
    if not headings:
        raise ValueError("No tasks")
    for h in headings:
        start = h.end()
        end = start + re.search(r"\n#{2,4} |\Z", doc[start:]).start()
        body = doc[start:end]
        fields = {}
        for name in ("Status", "Depends", "Work", "Acceptance", "Evidence"):
            items = re.findall(r"^- " + name + r": (\S.*)$", body, re.M)
            if len(items) != 1:
                raise ValueError(f"{h[1]} needs exactly one nonempty {name}")
            fields[name] = items[0]
        deps = tuple(x.strip() for x in fields["Depends"].split(",")) if fields["Depends"] != "-" else ()
        if h[1] in result or fields["Status"] not in STATUSES:
            raise ValueError(f"Duplicate task or invalid status: {h[1]}")
        if fields["Status"] in OUTCOMES and fields["Evidence"] == "-":
            raise ValueError(f"{h[1]} needs evidence or a precise blocker")
        result[h[1]] = Entry(h[1], h[2], fields["Status"], deps, body, start, end)

    def check(key: str, seen: frozenset[str]) -> None:
        if key not in result:
            raise ValueError(f"Dependency missing: {key}")
        if key in seen:
            raise ValueError(f"Dependency cycle: {key}")
        for dep in result[key].deps:
            check(dep, seen | {key})

    for key in result:
        check(key, frozenset())
    if sum(x.status == "IN PROGRESS" for x in result.values()) > 1:
        raise ValueError("More than one task is in progress")
    return result


def next_task(items: dict[str, Entry]) -> Entry | None:
    if any(e.status == "IN PROGRESS" for e in items.values()):
        return None
    return next((e for e in items.values()
                 if e.status == "OPEN" and all(items[d].status == "DONE" for d in e.deps)), None)


def mutate(doc: str, e: Entry, status: str, note: str | None = None) -> str:
    body = re.sub(r"(?m)^- Status: .+$", "- Status: " + status, e.body, count=1)
    if note:
        def revise(m: re.Match) -> str:
            prior = "" if m[1] == "-" else m[1] + " | "
            return "- Evidence: " + prior + f"{date.today().isoformat()} {status}: {note}"
        body = re.sub(r"(?m)^- Evidence: (.+)$", revise, body, count=1)
    output = doc[:e.start] + body + doc[e.end:]
    parse(output)
    return output


def write(path: Path, old: str, new: str) -> None:
    # For concurrent GitHub work use a non-force fast-forward after committing.
    if path.read_text(encoding="utf-8") != old:
        raise ValueError("TASKS.md changed; reload before saving")
    with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", newline="\n",
                                     dir=path.parent, delete=False) as f:
        f.write(new)
        candidate = f.name
    try:
        os.replace(candidate, path)
    finally:
        if os.path.exists(candidate):
            os.unlink(candidate)


def main() -> int:
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8")
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--file", type=Path, default=DEFAULT)
    sub = p.add_subparsers(required=True, dest="cmd")
    for name in ("check", "next", "claim", "current"):
        sub.add_parser(name)
    for name in ("finish", "reopen"):
        q = sub.add_parser(name)
        q.add_argument("id")
        if name == "finish":
            q.add_argument("status", choices=OUTCOMES)
        q.add_argument("--note", required=True, help="Test proof, blocking condition or recorded approval")
    a = p.parse_args()
    doc = a.file.read_text(encoding="utf-8")
    items = parse(doc)
    if a.cmd == "check":
        print(f"{len(items)} tasks: " + ", ".join(f"{s}={sum(x.status == s for x in items.values())}" for s in STATUSES))
    elif a.cmd in ("next", "current", "claim"):
        active = next((e for e in items.values() if e.status == "IN PROGRESS"), None)
        e = active if a.cmd == "current" else next_task(items)
        if not e:
            print(f"Resume {active.id} first." if active else "No task available.")
            return 3
        if a.cmd == "claim":
            write(a.file, doc, mutate(doc, e, "IN PROGRESS"))
        print(f"{e.id} — {e.title}" + e.body)
    else:
        note = " ".join(a.note.split())
        if not note or len(note) > 800:
            raise ValueError("Use one nonempty evidence note of at most 800 characters")
        if a.id not in items:
            raise ValueError("Unknown task")
        e = items[a.id]
        if a.cmd == "finish":
            if e.status != "IN PROGRESS":
                raise ValueError("Only the active task can be finished")
            target = a.status
        else:
            if e.status not in {"BLOCKED", "OWNER APPROVAL"}:
                raise ValueError("Only blocked/approval tasks can be reopened")
            target = "OPEN"
        write(a.file, doc, mutate(doc, e, target, note))
        print(f"{a.id}: {target}")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (ValueError, OSError) as e:
        print(f"Error: {e}", file=sys.stderr)
        raise SystemExit(2)
