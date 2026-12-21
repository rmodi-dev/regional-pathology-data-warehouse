"""Normalize trailing whitespace and final newlines on git-tracked text files.

Run before and after every gate. The pre-commit hooks fail a commit on violations;
this script is the fixer that keeps the tree clean beforehand. It preserves each
file's dominant line ending so CRLF checkouts on Windows are not churned, and it
never re-wraps prose: Markdown line flow belongs to the reader's window.

The generated Power BI project tree is skipped: Desktop owns the formatting of its
own artifact, and re-normalizing it on every save would bury real report changes in
whitespace churn (D82). The pre-commit text fixers exclude the same tree.
"""

from __future__ import annotations

import re
import subprocess
from pathlib import Path

SKIP_SUFFIXES = {
    ".abf",
    ".gif",
    ".gz",
    ".ico",
    ".jpeg",
    ".jpg",
    ".pbix",
    ".pdf",
    ".png",
    ".vhd",
    ".vhdx",
    ".whl",
    ".zip",
}
SKIP_PREFIXES = ("infra/seed/", "infra/logs/")
GENERATED_PBIP = re.compile(r"^powerbi/.*(\.pbip$|\.Report/|\.SemanticModel/)")


def tracked_files() -> list[str]:
    result = subprocess.run(["git", "ls-files", "-z"], capture_output=True, check=True)
    return [name for name in result.stdout.decode("utf-8").split("\0") if name]


def tidy_bytes(raw: bytes) -> bytes:
    eol = b"\r\n" if b"\r\n" in raw else b"\n"
    cleaned = [line.rstrip(b" \t") for line in raw.splitlines()]
    while cleaned and cleaned[-1] == b"":
        cleaned.pop()
    if not cleaned:
        return b""
    return eol.join(cleaned) + eol


def main() -> None:
    changed: list[str] = []
    for name in tracked_files():
        if name.startswith(SKIP_PREFIXES) or Path(name).suffix.lower() in SKIP_SUFFIXES:
            continue
        if GENERATED_PBIP.search(name):
            continue
        path = Path(name)
        if not path.is_file():
            continue
        raw = path.read_bytes()
        tidied = tidy_bytes(raw)
        if tidied != raw:
            path.write_bytes(tidied)
            changed.append(name)
    for name in changed:
        print(f"tidied {name}")
    print(f"{len(changed)} file(s) changed")


if __name__ == "__main__":
    main()
