#!/usr/bin/env python3
"""Check every relative Markdown link and #anchor in the repository.

External (http/https/mailto) links are not fetched. A link fails when its
target file does not exist, or when its #fragment matches neither a heading
slug (GitHub's rules) nor an explicit <a id="..."> / <a name="..."> in the
target. Exits 1 with one line per broken link.

    python3 scripts/check_links.py
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LINK = re.compile(r"(?<!!)\[[^\]]*\]\(([^)\s]+)(?:\s+\"[^\"]*\")?\)")
HEADING = re.compile(r"^#{1,6}\s+(.*?)\s*#*\s*$")
EXPLICIT = re.compile(r"<a\s+(?:id|name)=\"([^\"]+)\"", re.IGNORECASE)
FENCE = re.compile(r"^\s*(```|~~~)")


def github_slug(text: str) -> str:
    text = re.sub(r"<[^>]+>", "", text)  # inline HTML
    text = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", text)  # links keep their text
    text = text.strip().lower()
    text = re.sub(r"[^\w\- ]", "", text)
    return text.replace(" ", "-")


def anchors(path: Path) -> set[str]:
    found: set[str] = set()
    seen: dict[str, int] = {}
    in_fence = False
    for line in path.read_text(encoding="utf-8").splitlines():
        if FENCE.match(line):
            in_fence = not in_fence
            continue
        if in_fence:
            continue
        found.update(a.lower() for a in EXPLICIT.findall(line))
        match = HEADING.match(line)
        if match:
            slug = github_slug(match.group(1))
            count = seen.get(slug, 0)
            seen[slug] = count + 1
            found.add(slug if count == 0 else f"{slug}-{count}")
    return found


def links(path: Path):
    in_fence = False
    for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if FENCE.match(line):
            in_fence = not in_fence
            continue
        if not in_fence:
            for target in LINK.findall(line):
                yield number, target


def main() -> int:
    broken: list[str] = []
    cache: dict[Path, set[str]] = {}
    files = sorted(p for p in ROOT.rglob("*.md") if ".git" not in p.parts)
    for md in files:
        for number, target in links(md):
            if re.match(r"^[a-z][a-z0-9+.-]*:", target, re.IGNORECASE):
                continue  # http:, https:, mailto: ...
            path, _, fragment = target.partition("#")
            resolved = (md.parent / path).resolve() if path else md
            where = f"{md.relative_to(ROOT)}:{number}"
            if not resolved.exists():
                broken.append(f"{where}: {target} -> no such file")
                continue
            if fragment and resolved.suffix.lower() == ".md":
                if resolved not in cache:
                    cache[resolved] = anchors(resolved)
                if fragment.lower() not in cache[resolved]:
                    broken.append(f"{where}: {target} -> no heading or anchor #{fragment}")
    for line in broken:
        print(line)
    print(f"{len(files)} Markdown files checked, {len(broken)} broken link(s).")
    return 1 if broken else 0


if __name__ == "__main__":
    sys.exit(main())
