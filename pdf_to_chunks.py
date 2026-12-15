#!/usr/bin/env python3
"""Convert public PDF links to Markdown with the Apify Actor classical_warbler/pdf-to-markdown,
then split the Markdown into heading-aware chunks (JSON Lines) that are ready for a RAG index.

Each chunk keeps its source, the heading path and the first page it appears on.

Usage:
    export APIFY_TOKEN=...
    python pdf_to_chunks.py https://example.com/report.pdf --pages 20 --max-chars 1500 --out chunks.jsonl
"""
import argparse
import json
import os
import re
import sys
from decimal import Decimal

from apify_client import ApifyClient

ACTOR = "classical_warbler/pdf-to-markdown"
PAGE_RE = re.compile(r"^<!-- page (\d+)(?::.*)? -->$")
HEADING_RE = re.compile(r"^(#{1,6})\s+(.*\S)\s*$")


def split_markdown(markdown: str, max_chars: int):
    """Yield (heading_path, first_page, text) chunks no longer than max_chars where possible."""
    path: list[tuple[int, str]] = []
    page = 1
    buf: list[str] = []
    buf_page = page

    def flush():
        text = "\n".join(buf).strip()
        if text:
            yield [h for _, h in path], buf_page, text
        buf.clear()

    for line in markdown.split("\n"):
        m = PAGE_RE.match(line.strip())
        if m:
            page = int(m.group(1))
            continue
        h = HEADING_RE.match(line)
        if h:
            yield from flush()
            level = len(h.group(1))
            while path and path[-1][0] >= level:
                path.pop()
            path.append((level, h.group(2)))
            buf_page = page
            continue
        if not buf:
            buf_page = page
        if sum(len(x) + 1 for x in buf) + len(line) > max_chars and line.strip() == "":
            yield from flush()
            continue
        buf.append(line)
    yield from flush()


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("urls", nargs="+", help="public PDF links")
    ap.add_argument("--pages", type=int, default=20, help="pages to convert per document")
    ap.add_argument("--max-chars", type=int, default=1500)
    ap.add_argument("--max-cost", default="0.05", help="stop if the run would cost more than this many USD")
    ap.add_argument("--out", default="chunks.jsonl")
    args = ap.parse_args()

    token = os.environ.get("APIFY_TOKEN")
    if not token:
        print("Set the APIFY_TOKEN environment variable first.", file=sys.stderr)
        return 2

    client = ApifyClient(token)
    run_input = {
        "documents": [{"url": u} for u in args.urls],
        "maxPagesPerDocument": args.pages,
        "includePageMarkers": True,
        "extractTables": True,
    }
    run = client.actor(ACTOR).call(run_input=run_input, max_total_charge_usd=Decimal(args.max_cost), logger=None)
    if run is None:
        print("The run did not finish.", file=sys.stderr)
        return 1
    print("Run %s finished with status %s" % (run.id, run.status))

    total = 0
    parts: dict[str, list[dict]] = {}
    for item in client.dataset(run.default_dataset_id).iterate_items():
        if item.get("recordType") != "data":
            print("  error row: %s %s" % (item.get("errorCode"), item.get("errorMessage")), file=sys.stderr)
            continue
        # Long documents can be split into several rows; join their Markdown in order.
        parts.setdefault(item["source"], []).append(item)

    with open(args.out, "w", encoding="utf-8") as fh:
        for source, items in parts.items():
            items.sort(key=lambda i: i.get("part") or 1)
            markdown = "\n".join(i["markdown"] for i in items)
            title = items[0].get("title")
            for n, (heading_path, page, text) in enumerate(split_markdown(markdown, args.max_chars), 1):
                record = {
                    "id": "%s#%d" % (items[0].get("fileName"), n),
                    "source": source,
                    "documentTitle": title,
                    "headingPath": heading_path,
                    "page": page,
                    "text": text,
                }
                fh.write(json.dumps(record, ensure_ascii=False) + "\n")
                total += 1
            print("%s: %d pages converted, %d headings, %d tables" % (
                items[0].get("fileName"), items[0].get("pagesProcessed"),
                items[0].get("headingCount"), items[0].get("tableCount")))
    print("Wrote %d chunks to %s" % (total, args.out))
    return 0 if total else 1


if __name__ == "__main__":
    sys.exit(main())
