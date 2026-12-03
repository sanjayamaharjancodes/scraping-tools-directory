"""ct-006: write the dated source text for Scrapfly's pricing from two saved copies of the vendor's page.

Usage: python -I ct-006/extract_source.py <pricing.html> <pricing.md> <fetched-UTC> <out.txt>

  pricing.html  saved copy of https://scrapfly.io/pricing     (the human-readable page)
  pricing.md    saved copy of https://scrapfly.io/pricing.md  (the page's Markdown version, offered by the vendor)

The output holds a header (URLs, fetch time, SHA-256 of each saved copy), part A (the Markdown version as served),
and part B (the HTML page's visible text: script and style bodies dropped, one text run per line, followed by the
questions and answers in its JSON-LD). Standard library only; the saved pages are read as data, nothing in them runs.
"""
import hashlib
import html.parser
import json
import sys

SKIP = {"script", "style", "noscript", "template", "svg"}
BLOCK = {"p", "div", "li", "tr", "td", "th", "h1", "h2", "h3", "h4", "h5", "h6", "section", "article",
         "br", "summary", "details", "dt", "dd", "header", "footer", "table", "ul", "ol", "span", "button", "a"}


class Text(html.parser.HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.skip = 0
        self.ld = False
        self.lines = []
        self.buf = []
        self.ld_blocks = []
        self.ld_buf = []

    def flush(self):
        s = " ".join("".join(self.buf).split())
        if s:
            self.lines.append(s)
        self.buf = []

    def handle_starttag(self, tag, attrs):
        if tag == "script" and dict(attrs).get("type") == "application/ld+json":
            self.ld = True
            self.ld_buf = []
            return
        if tag in SKIP:
            self.skip += 1
        elif tag in BLOCK:
            self.flush()

    def handle_endtag(self, tag):
        if tag == "script" and self.ld:
            self.ld = False
            self.ld_blocks.append("".join(self.ld_buf))
            return
        if tag in SKIP:
            self.skip = max(0, self.skip - 1)
        elif tag in BLOCK:
            self.flush()

    def handle_data(self, data):
        if self.ld:
            self.ld_buf.append(data)
        elif not self.skip:
            self.buf.append(data)


def ld_text(raw):
    out = []

    def walk(o):
        if isinstance(o, dict):
            if o.get("@type") == "Question":
                a = o.get("acceptedAnswer", {})
                a = a.get("text", "") if isinstance(a, dict) else ""
                out.append("Q: " + " ".join(str(o.get("name", "")).split()))
                out.append("A: " + " ".join(str(a).split()))
                return
            for v in o.values():
                walk(v)
        elif isinstance(o, list):
            for v in o:
                walk(v)

    try:
        walk(json.loads(raw))
    except ValueError:
        out.append("(JSON-LD block did not parse)")
    return out


def sha(path):
    with open(path, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


def main():
    html_path, md_path, fetched, dst = sys.argv[1:5]
    with open(html_path, encoding="utf-8", errors="replace") as f:
        doc = f.read()
    with open(md_path, encoding="utf-8", errors="replace") as f:
        md = f.read().replace("\r\n", "\n")
    p = Text()
    p.feed(doc)
    p.flush()
    ld = []
    for raw in p.ld_blocks:
        ld.extend(ld_text(raw))
    head = [
        "Scrapfly pricing, saved for ct-006 (Linear SAN-206): the source for every Scrapfly line corrected on 3 Dec 2026.",
        f"Fetched {fetched} with curl, no account, no login.",
        f"  https://scrapfly.io/pricing     sha256 {sha(html_path)}",
        f"  https://scrapfly.io/pricing.md  sha256 {sha(md_path)}",
        "Made by ct-006/extract_source.py. Part A is the Markdown version as served. Part B is the HTML page's",
        "visible text, one text run per line, then the questions and answers in its JSON-LD.",
        "This file is vendor text kept as evidence; it is not published on the site (see _config.yml).",
        "",
    ]
    with open(dst, "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(head) + "\n")
        f.write("=== PART A: https://scrapfly.io/pricing.md ===\n")
        f.write(md.rstrip("\n") + "\n\n")
        f.write("=== PART B: https://scrapfly.io/pricing (visible text) ===\n")
        f.write("\n".join(p.lines) + "\n")
        if ld:
            f.write("\n=== PART B, JSON-LD questions and answers on the same page ===\n")
            f.write("\n".join(ld) + "\n")
    print(f"part A {md.count(chr(10))} lines, part B {len(p.lines)} lines + {len(ld)} JSON-LD lines -> {dst}")


if __name__ == "__main__":
    main()
