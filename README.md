# pdf-to-rag-chunks

We're on Product Hunt today, and feedback is welcome: [PDF to Markdown Converter on Product Hunt](https://www.producthunt.com/posts/pdf-to-markdown-converter-3)

Convert public **PDF links to Markdown** and split the result into **heading-aware chunks** (JSON Lines) that you can embed and load into a RAG index. Each chunk keeps its source file, the heading path and the page it starts on. It uses the Apify Actor [PDF to Markdown Converter for LLMs & RAG (No OCR)](https://apify.com/classical_warbler/pdf-to-markdown), which reads the PDF's text layer (no OCR, no AI model, so the same PDF gives the same Markdown).

## Setup

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
export APIFY_TOKEN="<your Apify API token>"
```

## Run

```bash
python pdf_to_chunks.py https://nvlpubs.nist.gov/nistpubs/CSWP/NIST.CSWP.29.pdf --pages 20 --max-chars 1500 --out chunks.jsonl
```

Options: `--pages N` (pages per document), `--max-chars N` (target chunk size), `--max-cost USD` (hard spending cap for the run, default 0.05), `--out FILE`.

Each line of `chunks.jsonl` looks like this (real output, shortened):

```json
{"id": "NIST.CSWP.29.pdf#2", "source": "https://nvlpubs.nist.gov/nistpubs/CSWP/NIST.CSWP.29.pdf", "documentTitle": "The NIST Cybersecurity Framework (CSF) 2.0", "headingPath": ["The NIST Cybersecurity Framework (CSF) 2.0", "National Institute of Standards and Technology", "Abstract"], "page": 2, "text": "The NIST Cybersecurity Framework (CSF) 2.0 provides guidance to industry, ..."}
```

## Tested

One live run on Dec 14, 2026 ET with `--pages 3 --max-chars 1200` on the NIST CSF 2.0 PDF (apify-client 3.6.0, Python 3.13): status SUCCEEDED, 1 document, 3 pages converted, 8 headings, 0 tables, 7 chunks written, exit code 0. Output is in `example-output/` (`chunks.jsonl`, `run.log`).

## Limits

- Text-layer PDFs only: scanned pages are not converted (no OCR). Tables are detected from their ruling lines.
- The chunker splits on Markdown headings first, then on blank lines once a chunk would pass `--max-chars`. A single paragraph longer than the limit is kept whole.
- Public `http`/`https` links only, up to 50 MB and 500 pages per document.

## Cost

$0.004 per converted document ($4 per 1,000) plus a small start event (about $0.0002 at the default 4 GB). The test above converted 1 document. Error rows are not charged.

## License

MIT, see LICENSE.
