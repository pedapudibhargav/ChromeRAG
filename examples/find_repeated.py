"""List lines that appear in the chunks of many different pages.

Input: a JSONL file with one chunk per line, {"source": "<page>", "text": "<chunk text>"}.
Usage: python find_repeated.py chunks.jsonl
"""

import json
import sys
from collections import defaultdict

pages = defaultdict(set)
with open(sys.argv[1], encoding="utf-8") as chunks:
    for row in map(json.loads, chunks):
        for line in row["text"].splitlines():
            line = " ".join(line.split())
            if len(line) >= 20:  # shorter lines repeat for honest reasons
                pages[line].add(row["source"])

total = len(set().union(*pages.values()))
for line, sources in sorted(pages.items(), key=lambda item: -len(item[1])):
    if len(sources) >= max(3, total / 4):
        print(f"{len(sources)} of {total} pages: {line[:90]}")
