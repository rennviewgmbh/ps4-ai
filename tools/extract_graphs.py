#!/usr/bin/env python3
"""Extract the inline SVG charts from the HTML reports into standalone SVG files.
The report SVGs are styled by the page's CSS; this adds an equivalent light-theme
<style> block so each file renders on its own (e.g. on GitHub).
Usage: extract_graphs.py <report.html> <out_dir> <prefix>"""
import os, re, sys

STYLE = ("<style>.ct{font:600 14px system-ui,-apple-system,Segoe UI,Roboto,sans-serif;fill:#111827}"
         ".ax{font:11px system-ui,-apple-system,Segoe UI,Roboto,sans-serif;fill:#6b7280}"
         ".val{font:10.5px system-ui,-apple-system,Segoe UI,Roboto,sans-serif;fill:#111827}"
         ".grid{stroke:#e5e7eb;stroke-width:1}</style>"
         '<rect width="100%" height="100%" fill="#ffffff"/>')

src, out, prefix = sys.argv[1], sys.argv[2], sys.argv[3]
os.makedirs(out, exist_ok=True)
html = open(src, encoding="utf-8").read()
for i, svg in enumerate(re.findall(r"<svg.*?</svg>", html, re.S), 1):
    title = re.search(r'aria-label="([^"]+)"', svg).group(1)
    slug = re.sub(r"[^a-z0-9]+", "-", title.lower()).strip("-")[:60]
    svg = svg.replace('class="chart"', 'xmlns="http://www.w3.org/2000/svg"', 1)
    svg = re.sub(r"(<svg[^>]*>)", r"\1" + STYLE, svg, count=1)
    path = os.path.join(out, f"{prefix}-{i:02d}-{slug}.svg")
    open(path, "w", encoding="utf-8").write(svg)
    print(path)
