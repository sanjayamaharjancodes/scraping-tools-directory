"""ct-006: print every value in the given JSON files whose key path or text mentions Scrapfly.

Usage: python -I ct-006/dump_json_scrapfly.py <file.json> [...]

Reads each file with json (no grep or regex over raw JSON), walks it, and prints the path and value of every
string leaf containing "scrapfly" (case ignored) and every leaf inside an object that mentions Scrapfly.
"""
import json
import sys


def walk(o, path, hit, out):
    if isinstance(o, dict):
        here = hit or any(isinstance(v, str) and "scrapfly" in v.lower() for v in o.values())
        for k, v in o.items():
            walk(v, f"{path}.{k}", here or "scrapfly" in str(k).lower(), out)
    elif isinstance(o, list):
        for i, v in enumerate(o):
            walk(v, f"{path}[{i}]", hit, out)
    else:
        if hit or (isinstance(o, str) and "scrapfly" in o.lower()):
            out.append((path, o))


def main():
    for fn in sys.argv[1:]:
        with open(fn, encoding="utf-8") as f:
            data = json.load(f)
        out = []
        walk(data, "$", False, out)
        print(f"== {fn}: {len(out)} leaves")
        for p, v in out:
            print(f"{p} = {json.dumps(v, ensure_ascii=False)}")


if __name__ == "__main__":
    main()
