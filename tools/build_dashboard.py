#!/usr/bin/env python3
"""Writes index.html (self-contained dashboard) from field_data.json, config.json and results/results.json."""
import json, os

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

def main():
    data = {
        "field": json.load(open(os.path.join(HERE, "field_data.json"), encoding="utf-8")),
        "config": json.load(open(os.path.join(HERE, "config.json"), encoding="utf-8")),
        "results": json.load(open(os.path.join(HERE, "results", "results.json"), encoding="utf-8")),
    }
    tpl = open(os.path.join(HERE, "tools", "dashboard_template.html"), encoding="utf-8").read()
    out = tpl.replace("/*__DATA__*/null", json.dumps(data, ensure_ascii=False))
    open(os.path.join(HERE, "index.html"), "w", encoding="utf-8").write(out)
    print("index.html written")

if __name__ == "__main__":
    main()
