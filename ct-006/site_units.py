"""ct-006: split the published site into text units and keep those that mention Scrapfly.

A unit is the direct text of one block element (p, li, tr, div, h1-h6, title, summary), a meta description, a JSON-LD
string, or one vendor entry in an inline script. Imported by check_scrapfly.py; run alone it lists the units:

    python -I ct-006/site_units.py <site-root>
"""
import html.parser
import json
import os
import re
import sys

BLOCKS = {"p", "li", "tr", "div", "h1", "h2", "h3", "h4", "h5", "h6", "title", "summary", "figcaption", "th"}
VOID = {"meta", "link", "br", "img", "input", "hr", "source"}


def published_files(root):
    """Files GitHub Pages serves: everything at the root and in folders not excluded by _config.yml."""
    excluded = set()
    with open(os.path.join(root, "_config.yml"), encoding="utf-8") as f:
        for line in f:
            m = re.match(r"\s+-\s+(\S+)\s*$", line)
            if m:
                excluded.add(m.group(1).strip("/"))
    out = []
    for dirpath, dirnames, filenames in os.walk(root):
        rel = os.path.relpath(dirpath, root).replace("\\", "/")
        top = rel.split("/")[0]
        if rel != "." and (top.startswith(".") or top.startswith("_") or top in excluded):
            dirnames[:] = []
            continue
        dirnames[:] = [d for d in dirnames if not d.startswith(".")]
        for fn in filenames:
            if fn.endswith((".html", ".json", ".txt", ".js")):
                out.append(os.path.normpath(os.path.join(rel, fn)).replace("\\", "/"))
    return sorted(out), sorted(excluded)


class Units(html.parser.HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.stack = []          # open block buffers: [tag, [text parts]]
        self.units = []          # (kind, text); kind carries the section heading for units under an h2/h3
        self.script = None       # (attrs, parts) while inside <script>
        self.style = 0
        self.heading = ""

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "script":
            self.script = (a, [])
            return
        if tag == "style":
            self.style += 1
            return
        if tag == "meta" and a.get("name") == "description":
            self.units.append(("meta description", a.get("content", "")))
        if tag in ("td", "th") and self.stack and self.stack[-1][0] == "tr":
            self.stack[-1][1].append(" | ")
        if tag in BLOCKS:
            self.stack.append([tag, []])

    def handle_endtag(self, tag):
        if tag == "script" and self.script is not None:
            a, parts = self.script
            self.script = None
            body = "".join(parts)
            if a.get("type") == "application/ld+json":
                self.units.extend(("json-ld", s) for s in json_strings(json.loads(body)))
            elif not a.get("src"):
                self.units.extend(("script", s) for s in script_entries(body))
            return
        if tag == "style":
            self.style = max(0, self.style - 1)
            return
        if tag in BLOCKS:
            for i in range(len(self.stack) - 1, -1, -1):
                if self.stack[i][0] == tag:
                    t, parts = self.stack.pop(i)
                    text = " ".join("".join(parts).split()).strip(" |")
                    if t in ("h1", "h2", "h3"):
                        self.heading = text
                    if text:
                        self.units.append((f"{t} under '{self.heading}'" if t not in ("h1", "h2", "h3") and
                                           self.heading else t, text))
                    break

    def handle_data(self, data):
        if self.script is not None:
            self.script[1].append(data)
        elif not self.style and self.stack:
            self.stack[-1][1].append(data)


def json_strings(o):
    if isinstance(o, dict):
        for v in o.values():
            yield from json_strings(v)
    elif isinstance(o, list):
        for v in o:
            yield from json_strings(v)
    elif isinstance(o, str):
        yield o


def script_entries(body):
    """Split an inline script into vendor entries ({id: '...'} or { n: "..." } objects) and the rest, line by line."""
    starts = [m.start() for m in re.finditer(r"\{\s*(?:id|n)\s*:\s*['\"]", body)]
    if not starts:
        yield from (l.strip() for l in body.splitlines() if l.strip())
        return
    head = body[:starts[0]]
    yield from (l.strip() for l in head.splitlines() if l.strip())
    for i, s in enumerate(starts):
        end = starts[i + 1] if i + 1 < len(starts) else body.find("];", s)
        if end == -1:
            end = len(body)
        yield " ".join(body[s:end].split())
    rest = body[body.find("];", starts[-1]):]
    yield from (l.strip() for l in rest.splitlines() if l.strip())


def units_of(root, rel):
    with open(os.path.join(root, rel), encoding="utf-8") as f:
        return units_from_text(rel, f.read())


def units_from_text(rel, text):
    if rel.endswith(".html"):
        p = Units()
        p.feed(text)
        return p.units
    if rel.endswith(".json"):
        data = json.loads(text)
        out = []
        if isinstance(data, dict) and isinstance(data.get("vendors"), list):
            for v in data["vendors"]:
                out.append(("vendor record", json.dumps(v, ensure_ascii=False, sort_keys=True)))
        else:
            out.extend(("json string", s) for s in json_strings(data))
        return out
    if rel.endswith(".js"):
        return [("script", s) for s in script_entries(text)]
    return [("line", l.strip()) for l in text.splitlines() if l.strip()]


def is_scrapfly(kind, text):
    """Names Scrapfly, or one of its own terms (the Discovery plan, the Unblocker), or sits under a Scrapfly heading."""
    if "scrapfly" in text.lower() or re.search(r"\bDiscovery\b|\bUnblocker\b", text):
        return True
    m = re.search(r"under '(.*)'$", kind)
    return bool(m and "scrapfly" in m.group(1).lower())


def scrapfly_units(root, files=None):
    all_files, excluded = published_files(root)
    out = []
    for rel in files or all_files:
        for kind, text in units_of(root, rel):
            if is_scrapfly(kind, text):
                out.append((rel, kind, text))
    return out, all_files, excluded


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    units, files, excluded = scrapfly_units(sys.argv[1])
    print(f"published files scanned: {len(files)} (excluded folders: {', '.join(excluded)})")
    for rel, kind, text in units:
        flag = "digits" if re.search(r"\d", text) else "no digits"
        print(f"--- {rel} [{kind}] ({flag})\n{text}")
