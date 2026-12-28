"""Check Markdown docs: table rows have the header's cell count, and relative links and anchors resolve.
Run from the project root: uv run python research/check_docs.py"""

import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
FILES = [ROOT / "AGENTS.md", ROOT / "README.md", *sorted((ROOT / "docs").glob("*.md"))]


def anchor(heading: str) -> str:
    h = re.sub(r"[^\w\- ]", "", heading.strip().lower())
    return h.replace(" ", "-")


anchors = {p: {anchor(line.lstrip("#")) for line in p.read_text().splitlines() if line.startswith("#")} for p in FILES}
problems = 0
for p in FILES:
    in_code, header = False, None
    for i, line in enumerate(p.read_text().splitlines(), 1):
        if line.startswith("```"):
            in_code = not in_code
        if in_code:
            continue
        if line.startswith("|"):
            cells = len(re.split(r"(?<!\\)\|", line.strip().strip("|")))
            if header is None:
                header = cells
            elif cells != header:
                print(f"{p.relative_to(ROOT)}:{i}: {cells} cells, header has {header}")
                problems += 1
        else:
            header = None
        for target in re.findall(r"\]\(([^)]+)\)", line):
            if target.startswith("http"):
                continue
            file, _, frag = target.partition("#")
            dest = (p.parent / file).resolve() if file else p
            if not dest.exists():
                print(f"{p.relative_to(ROOT)}:{i}: missing file {file}")
                problems += 1
            elif frag and dest in anchors and frag not in anchors[dest]:
                print(f"{p.relative_to(ROOT)}:{i}: missing anchor #{frag}")
                problems += 1
print("doc problems:", problems)
sys.exit(1 if problems else 0)
