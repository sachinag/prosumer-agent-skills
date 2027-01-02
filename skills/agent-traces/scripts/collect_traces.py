#!/usr/bin/env python3
"""Collect AI chat and coding-agent traces from this computer into one folder.

  python3 collect_traces.py --dry-run               # show what would be copied
  python3 collect_traces.py                         # local sessions + Codex cloud
  python3 collect_traces.py --exports ~/Downloads/ai-exports

Never changes or deletes the originals, uploads nothing, and skips known login
files. Transcripts can still contain secrets, so keep the archive private. Safe
to re-run: copies stay in the archive after a tool deletes its original.
Needs Python 3.8+ and nothing else.
"""
import argparse
import json
import os
import shutil
import subprocess
import sys
import zipfile
from datetime import datetime
from pathlib import Path

HOME = Path.home()
CLAUDE = Path(os.environ.get("CLAUDE_CONFIG_DIR") or HOME / ".claude")
CODEX = Path(os.environ.get("CODEX_HOME") or HOME / ".codex")
SKIP_NAMES = {"auth.json", ".credentials.json", "oauth_creds.json", ".env", ".DS_Store"}
SINGLE_FILES = [
    ("claude-code/history.jsonl", CLAUDE / "history.jsonl"),
    ("codex/history.jsonl", CODEX / "history.jsonl"),
]


def sources():
    """(label, folder, filename patterns searched at any depth)"""
    gem = HOME / ".gemini"
    out = [
        # Teleported cloud sessions land in projects/ too.
        ("claude-code/projects", CLAUDE / "projects", ["*"]),
        ("codex/sessions", CODEX / "sessions", ["*"]),
        ("codex/archived_sessions", CODEX / "archived_sessions", ["*"]),
        ("gemini-cli/tmp", gem / "tmp", ["*.json", "*.jsonl"]),
        ("antigravity/cli-brain", gem / "antigravity-cli" / "brain", ["*"]),
        ("antigravity/cli-conversations", gem / "antigravity-cli" / "conversations", ["*"]),
        ("antigravity/brain", gem / "antigravity" / "brain", ["*"]),
        ("antigravity/conversations", gem / "antigravity" / "conversations", ["*"]),
        ("antigravity/implicit", gem / "antigravity" / "implicit", ["*"]),
    ]
    # Claude desktop agent sessions. Best-known locations; skipped if absent.
    for base in (HOME / "Library/Application Support/Claude",
                 Path(os.environ.get("APPDATA") or HOME / "AppData/Roaming") / "Claude",
                 HOME / ".config/Claude"):
        out.append(("claude-desktop", base / "local-agent-mode-sessions", ["*.jsonl"]))
    return out


def copy(src, dst, dry):
    """Copy when new or changed. Returns 'new', 'updated', 'same' or 'failed'."""
    try:
        s = src.stat()
        state = "new"
        if dst.exists():
            d = dst.stat()
            if d.st_size == s.st_size and int(d.st_mtime) == int(s.st_mtime):
                return "same"
            state = "updated"
        if dry:
            return state
        dst.parent.mkdir(parents=True, exist_ok=True)
        if state == "updated" and s.st_size < dst.stat().st_size:
            # The original shrank: keep the longer, older copy as well.
            stamp = datetime.now().strftime("%Y%m%d-%H%M%S-%f")
            dst.replace(dst.with_name(f"{dst.name}.before-{stamp}"))
        shutil.copy2(src, dst)
        return state
    except OSError as e:
        print(f"  ! could not copy {src}: {e}", file=sys.stderr)
        return "failed"


def collect_local(dest, dry, report):
    for label, root, patterns in sources():
        if not root.is_dir():
            continue
        row = report.setdefault(label, dict(new=0, updated=0, same=0, failed=0))
        seen = set()
        for pat in patterns:
            for f in root.rglob(pat):
                if f in seen or f.name in SKIP_NAMES or f.is_symlink() or not f.is_file():
                    continue
                seen.add(f)
                row[copy(f, dest / "local" / label / f.relative_to(root), dry)] += 1
    for label, f in SINGLE_FILES:
        if f.is_file():
            row = report.setdefault(label, dict(new=0, updated=0, same=0, failed=0))
            row[copy(f, dest / "local" / label, dry)] += 1


def run(cmd):
    return subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                          stdin=subprocess.DEVNULL, timeout=120,
                          encoding="utf-8", errors="replace")


def collect_codex_cloud(dest, dry, report):
    """Task list, status and final diff. The CLI doesn't expose full transcripts."""
    name = "codex-cloud (list, status, diff)"
    exe = shutil.which("codex")
    if not exe:
        report[name] = "skipped: codex command not found"
        return
    if dry:
        report[name] = "would query the codex CLI"
        return
    tasks, cursor, seen = [], None, set()
    try:
        while True:
            cmd = [exe, "cloud", "list", "--json", "--limit", "20"]
            if cursor:
                cmd += ["--cursor", cursor]
            r = run(cmd)
            if r.returncode:
                why = (r.stderr.strip().splitlines() or ["unknown error"])[-1]
                report[name] = f"stopped after {len(tasks)} tasks: {why[:200]}"
                break
            page = json.loads(r.stdout)
            tasks += page.get("tasks", [])
            cursor = page.get("cursor")
            if not cursor or cursor in seen:
                break
            seen.add(cursor)
    except (OSError, ValueError, subprocess.TimeoutExpired) as e:
        report[name] = f"stopped after {len(tasks)} tasks: {e}"
    out = dest / "cloud" / "codex"
    diffs = 0
    if tasks:
        out.mkdir(parents=True, exist_ok=True)
        (out / "tasks.json").write_text(json.dumps(tasks, indent=2), encoding="utf-8")
    for t in tasks:
        tid = str(t.get("id") or "")
        if not tid or tid.startswith("-"):
            continue
        safe = "".join(c if c.isalnum() or c in "-_" else "_" for c in tid)
        for sub, ext in (("status", "status.txt"), ("diff", "patch")):
            try:
                r = run([exe, "cloud", sub, tid])
            except (OSError, subprocess.TimeoutExpired):
                continue
            # status exits non-zero for unfinished tasks but still prints.
            if r.stdout.strip() and (sub == "status" or r.returncode == 0):
                (out / f"{safe}.{ext}").write_text(r.stdout, encoding="utf-8")
                diffs += sub == "diff"
    report.setdefault(name, f"{len(tasks)} tasks, {diffs} diffs")


def identify(z):
    """Work out which service an account export came from."""
    try:
        with zipfile.ZipFile(z) as f:
            names = f.namelist()
            if any("Gemini" in n for n in names):
                return "gemini"
            for n in names:
                if n.endswith(".json") and "conversation" in n.lower():
                    with f.open(n) as h:
                        head = h.read(500_000)
                    if b'"chat_messages"' in head:
                        return "claude"
                    if b'"mapping"' in head:
                        return "chatgpt"
    except (zipfile.BadZipFile, OSError, RuntimeError):
        return "unreadable"
    return "unidentified"


def collect_exports(folder, dest, dry, report):
    zips = sorted(folder.glob("*.zip"))
    if not zips:
        report["account exports"] = f"no .zip files in {folder}"
    for z in zips:
        kind = identify(z)
        state = copy(z, dest / "cloud" / "account-exports" / kind / z.name, dry)
        report[f"export: {z.name}"] = f"{kind}, {state}"


def main():
    p = argparse.ArgumentParser(description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--dest", type=Path, default=HOME / "ai-traces")
    p.add_argument("--exports", type=Path, help="folder holding your account-export .zip files")
    p.add_argument("--no-cloud", action="store_true", help="don't query Codex cloud")
    p.add_argument("--dry-run", action="store_true")
    a = p.parse_args()
    dest = a.dest.expanduser().resolve()
    if a.exports and not a.exports.expanduser().is_dir():
        p.error(f"no such folder: {a.exports}")
    if not a.dry_run and not dest.exists():
        # Owner-only. An existing folder keeps the permissions it has.
        dest.mkdir(parents=True, mode=0o700)

    report = {}
    collect_local(dest, a.dry_run, report)
    if not a.no_cloud:
        collect_codex_cloud(dest, a.dry_run, report)
    if a.exports:
        collect_exports(a.exports.expanduser(), dest, a.dry_run, report)

    print("DRY RUN, nothing copied" if a.dry_run else f"Saved to {dest}")
    for k, v in report.items():
        if isinstance(v, dict):
            v = ", ".join(f"{n} {s}" for s, n in v.items() if n) or "empty"
        print(f"  {k:36} {v}")
    print("\nNot covered: Claude Code cloud sessions you haven't teleported,\n"
          "Codex cloud transcripts, and Antigravity remote-agent conversations.")
    if not a.dry_run:
        log = {"run": datetime.now().astimezone().isoformat(), "results": report}
        with open(dest / "runs.jsonl", "a", encoding="utf-8") as f:
            f.write(json.dumps(log) + "\n")


if __name__ == "__main__":
    main()
