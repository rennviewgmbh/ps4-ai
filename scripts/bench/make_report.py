#!/usr/bin/env python3
"""Build a self-contained HTML benchmark report (inline SVG charts) from a
ps4-bench.sh results directory. Usage: make_report.py <bench_dir> <out.html>"""
import csv, html, json, os, sys
from datetime import datetime, timezone

D, OUT = sys.argv[1], sys.argv[2]

def load(name):
    p = os.path.join(D, name + ".json")
    try:
        with open(p) as f:
            txt = f.read().strip()
        return json.loads(txt) if txt else []
    except (OSError, json.JSONDecodeError):
        return []

def test_name(r):
    if r["n_prompt"] and not r["n_gen"]:
        t = f"pp{r['n_prompt']}"
    else:
        t = f"tg{r['n_gen']}"
    return t

def pick(rows, **kw):
    out = []
    for r in rows:
        if all(r.get(k) == v for k, v in kw.items()):
            out.append(r)
    return out

def ts(rows, **kw):
    m = pick(rows, **kw)
    return round(m[0]["avg_ts"], 1) if m else None

cpu_thr = load("cpu_threads")
gpu_fa0 = load("gpu_fa0")
gpu_depth = load("gpu_prod_depth")
gpu_pp = load("gpu_prod_pp")
cpu_depth = load("cpu_depth")

system = {}
try:
    for line in open(os.path.join(D, "system.txt")):
        if "=" in line:
            k, v = line.split("=", 1)
            system[k.strip()] = v.strip()
except OSError:
    pass

thermal = []
try:
    with open(os.path.join(D, "thermal.csv")) as f:
        for row in csv.DictReader(f):
            thermal.append(row)
except OSError:
    pass

# ---------- key numbers ----------
cpu8_pp = ts(cpu_thr, n_threads=8, n_prompt=512, n_gen=0)
cpu8_tg = ts(cpu_thr, n_threads=8, n_prompt=0, n_gen=128)
fa0_pp = ts(gpu_fa0, n_prompt=512, n_gen=0)
fa0_tg = ts(gpu_fa0, n_prompt=0, n_gen=128)
prod_pp = ts(gpu_depth, n_prompt=512, n_gen=0, n_depth=0)
prod_tg = ts(gpu_depth, n_prompt=0, n_gen=128, n_depth=0)

def ratio(a, b):
    return f"{a / b:.1f}×" if a and b else "n/a"

# ---------- SVG helpers ----------
PALETTE = ["#6b7280", "#2563eb", "#16a34a", "#ea580c", "#9333ea"]

def esc(s):
    return html.escape(str(s))

def bar_chart(title, categories, series, unit="tok/s", w=640, h=300):
    """series: list of (name, [values per category])"""
    pad_l, pad_r, pad_t, pad_b = 56, 16, 36, 56
    vals = [v for _, vs in series for v in vs if v is not None]
    vmax = max(vals) * 1.15 if vals else 1
    pw, ph = w - pad_l - pad_r, h - pad_t - pad_b
    gw = pw / len(categories)
    bw = gw * 0.75 / len(series)
    s = [f'<svg viewBox="0 0 {w} {h}" class="chart" role="img" aria-label="{esc(title)}">',
         f'<text x="{pad_l}" y="20" class="ct">{esc(title)}</text>']
    for i in range(5):
        y = pad_t + ph - ph * i / 4
        s.append(f'<line x1="{pad_l}" x2="{w - pad_r}" y1="{y:.1f}" y2="{y:.1f}" class="grid"/>')
        s.append(f'<text x="{pad_l - 6}" y="{y + 4:.1f}" class="ax" text-anchor="end">{vmax * i / 4:.0f}</text>')
    s.append(f'<text x="14" y="{pad_t + ph / 2}" class="ax" transform="rotate(-90 14 {pad_t + ph / 2})" text-anchor="middle">{esc(unit)}</text>')
    for ci, cat in enumerate(categories):
        gx = pad_l + ci * gw + gw * 0.125
        for si, (name, vs) in enumerate(series):
            v = vs[ci]
            if v is None:
                continue
            bh = ph * v / vmax
            x = gx + si * bw
            y = pad_t + ph - bh
            s.append(f'<rect x="{x:.1f}" y="{y:.1f}" width="{bw - 3:.1f}" height="{bh:.1f}" fill="{PALETTE[si % len(PALETTE)]}" rx="2"><title>{esc(name)} · {esc(cat)}: {v} {esc(unit)}</title></rect>')
            s.append(f'<text x="{x + (bw - 3) / 2:.1f}" y="{y - 4:.1f}" class="val" text-anchor="middle">{v:g}</text>')
        s.append(f'<text x="{pad_l + ci * gw + gw / 2:.1f}" y="{pad_t + ph + 18}" class="ax" text-anchor="middle">{esc(cat)}</text>')
    lx = pad_l
    for si, (name, _) in enumerate(series):
        s.append(f'<rect x="{lx}" y="{h - 18}" width="10" height="10" fill="{PALETTE[si % len(PALETTE)]}"/>')
        s.append(f'<text x="{lx + 14}" y="{h - 9}" class="ax">{esc(name)}</text>')
        lx += 22 + 7 * len(name)
    s.append("</svg>")
    return "\n".join(s)

def line_chart(title, xs, series, xlabel, unit="tok/s", w=640, h=300, xfmt=str, bands=None, ymin0=True):
    pad_l, pad_r, pad_t, pad_b = 56, 16, 36, 60
    vals = [v for _, vs in series for v in vs if v is not None]
    if not vals or not xs:
        return f'<p class="muted">{esc(title)}: no data</p>'
    vmin = 0 if ymin0 else min(vals) - 3
    vmax = max(vals) * (1.12 if ymin0 else 1.0) + (0 if ymin0 else 3)
    x0, x1 = min(xs), max(xs)
    pw, ph = w - pad_l - pad_r, h - pad_t - pad_b
    X = lambda x: pad_l + (pw * (x - x0) / (x1 - x0) if x1 != x0 else pw / 2)
    Y = lambda v: pad_t + ph - ph * (v - vmin) / (vmax - vmin)
    s = [f'<svg viewBox="0 0 {w} {h}" class="chart" role="img" aria-label="{esc(title)}">',
         f'<text x="{pad_l}" y="20" class="ct">{esc(title)}</text>']
    if bands:
        for (bx0, bx1, label, color) in bands:
            s.append(f'<rect x="{X(bx0):.1f}" y="{pad_t}" width="{max(X(bx1) - X(bx0), 1):.1f}" height="{ph}" fill="{color}" opacity="0.13"><title>{esc(label)}</title></rect>')
    for i in range(5):
        v = vmin + (vmax - vmin) * i / 4
        y = Y(v)
        s.append(f'<line x1="{pad_l}" x2="{w - pad_r}" y1="{y:.1f}" y2="{y:.1f}" class="grid"/>')
        s.append(f'<text x="{pad_l - 6}" y="{y + 4:.1f}" class="ax" text-anchor="end">{v:.0f}</text>')
    s.append(f'<text x="14" y="{pad_t + ph / 2}" class="ax" transform="rotate(-90 14 {pad_t + ph / 2})" text-anchor="middle">{esc(unit)}</text>')
    ticks = xs if len(xs) <= 8 else [xs[int(i * (len(xs) - 1) / 6)] for i in range(7)]
    for x in ticks:
        s.append(f'<text x="{X(x):.1f}" y="{pad_t + ph + 16}" class="ax" text-anchor="middle">{esc(xfmt(x))}</text>')
    s.append(f'<text x="{pad_l + pw / 2}" y="{pad_t + ph + 34}" class="ax" text-anchor="middle">{esc(xlabel)}</text>')
    for si, (name, vs) in enumerate(series):
        pts = [(X(x), Y(v), x, v) for x, v in zip(xs, vs) if v is not None]
        col = PALETTE[(si + 1) % len(PALETTE)] if len(series) > 1 else PALETTE[1]
        if len(series) > 1 and si == 0 and "CPU" in name:
            col = PALETTE[0]
        s.append('<polyline fill="none" stroke="%s" stroke-width="2.2" points="%s"/>' % (col, " ".join(f"{a:.1f},{b:.1f}" for a, b, _, _ in pts)))
        if len(pts) <= 12:
            for a, b, x, v in pts:
                s.append(f'<circle cx="{a:.1f}" cy="{b:.1f}" r="3.5" fill="{col}"><title>{esc(name)} @ {esc(xfmt(x))}: {v}</title></circle>')
                s.append(f'<text x="{a:.1f}" y="{b - 8:.1f}" class="val" text-anchor="middle">{v:g}</text>')
        series[si] = (name, vs, col)
    lx = pad_l
    for name, _, col in series:
        s.append(f'<rect x="{lx}" y="{h - 14}" width="10" height="10" fill="{col}"/>')
        s.append(f'<text x="{lx + 14}" y="{h - 5}" class="ax">{esc(name)}</text>')
        lx += 22 + 7 * len(name)
    s.append("</svg>")
    return "\n".join(s)

# ---------- charts ----------
charts = []

charts.append(("Headline: CPU vs GPU", bar_chart(
    "Qwen3-1.7B Q4_K_M — CPU (8 threads) vs PS4 GPU",
    ["Prompt reading (pp512)", "Text generation (tg128)"],
    [("CPU, 8 threads", [cpu8_pp, cpu8_tg]),
     ("GPU, flash-attn off, f16 KV", [fa0_pp, fa0_tg]),
     ("GPU, production (64K, q8/q4 KV)", [prod_pp, prod_tg])])))

depths = sorted({r["n_depth"] for r in gpu_depth})
cdepths = sorted({r["n_depth"] for r in cpu_depth})
alld = sorted(set(depths) | set(cdepths))
def dser(rows, kind, ds):
    out = []
    for d in ds:
        if kind == "pp":
            out.append(ts(rows, n_prompt=512, n_gen=0, n_depth=d))
        else:
            out.append(ts(rows, n_prompt=0, n_gen=128, n_depth=d))
    return out
kfmt = lambda x: f"{x // 1024}K" if x >= 1024 else str(x)
charts.append(("Context depth: prompt reading", line_chart(
    "Prompt reading speed as the context fills (pp512 at depth)", alld,
    [("CPU, 8 threads", dser(cpu_depth, "pp", alld)), ("GPU, production", dser(gpu_depth, "pp", alld))],
    "tokens already in context", xfmt=kfmt)))
charts.append(("Context depth: generation", line_chart(
    "Generation speed as the context fills (tg128 at depth)", alld,
    [("CPU, 8 threads", dser(cpu_depth, "tg", alld)), ("GPU, production", dser(gpu_depth, "tg", alld))],
    "tokens already in context", xfmt=kfmt)))

thr = sorted({r["n_threads"] for r in cpu_thr})
charts.append(("CPU thread scaling", bar_chart(
    "CPU thread scaling (Jaguar, 8 cores)", [f"{t} threads" for t in thr],
    [("pp512", [ts(cpu_thr, n_threads=t, n_prompt=512, n_gen=0) for t in thr]),
     ("tg128", [ts(cpu_thr, n_threads=t, n_prompt=0, n_gen=128) for t in thr])])))

pps = sorted({r["n_prompt"] for r in gpu_pp})
charts.append(("GPU prompt batch size", line_chart(
    "GPU prompt reading vs prompt length (production config)", pps,
    [("GPU, production", [ts(gpu_pp, n_prompt=p, n_gen=0) for p in pps])],
    "prompt tokens")))

# Hermes end-to-end: measured values from the live runs
charts.append(("Hermes end-to-end", bar_chart(
    "One Hermes agent turn (14,947-token prompt) — time in seconds",
    ["Prompt processing", "Whole turn"],
    [("CPU (did not finish: 8,192 tokens after 424 s)", [424.2, None]),
     ("GPU (measured)", [109.2, 125])], unit="seconds")))

# Thermal timeline
if thermal:
    t0 = int(thermal[0]["t"])
    xs = [(int(r["t"]) - t0) / 60 for r in thermal]
    temps = [int(r["apu_c"]) for r in thermal]
    bands, cur, start = [], None, 0
    colors = {"cpu": "#6b7280", "gpu": "#2563eb", "cooldown": "#16a34a", "idle": "#a3a3a3", "done": "#a3a3a3"}
    for x, r in zip(xs, thermal):
        if r["phase"] != cur:
            if cur is not None:
                bands.append((start, x, cur, colors.get(cur, "#999")))
            cur, start = r["phase"], x
    bands.append((start, xs[-1], cur, colors.get(cur, "#999")))
    charts.append(("Thermals", line_chart(
        "APU temperature during the benchmark (fan pinned at full speed)", xs,
        [("APU °C", temps)], "minutes (grey bands = CPU runs, blue = GPU runs, green = cooldown)",
        unit="°C", xfmt=lambda x: f"{x:.0f}", bands=bands, ymin0=False)))
    tmax = max(temps)
    gtt_max = max(int(r["gtt_mib"]) for r in thermal)
    avail_min = min(int(r["avail_mib"]) for r in thermal)
else:
    tmax = gtt_max = avail_min = None

# ---------- tables ----------
def rows_table(title, rows):
    if not rows:
        return ""
    h = [f"<h3>{esc(title)}</h3><table><tr><th>Backend</th><th>Threads</th><th>Flash attn</th><th>KV (K/V)</th><th>Test</th><th>Depth</th><th>tok/s</th><th>± stdev</th></tr>"]
    for r in rows:
        h.append("<tr><td>%s</td><td>%s</td><td>%s</td><td>%s/%s</td><td>%s</td><td>%s</td><td><b>%.1f</b></td><td>%.2f</td></tr>" % (
            esc(r.get("backends", "")), r.get("n_threads"), "on" if r.get("flash_attn") else "off",
            esc(r.get("type_k", "")), esc(r.get("type_v", "")), test_name(r), r.get("n_depth", 0),
            r["avg_ts"], r.get("stddev_ts", 0)))
    h.append("</table>")
    return "\n".join(h)

tables = "\n".join([
    rows_table("CPU thread scaling", cpu_thr),
    rows_table("GPU — flash attention off, f16 KV", gpu_fa0),
    rows_table("GPU — production config across context depth", gpu_depth),
    rows_table("GPU — prompt length scaling", gpu_pp),
    rows_table("CPU — across context depth", cpu_depth),
])

kpis = [
    ("Prompt reading speed-up", ratio(fa0_pp, cpu8_pp), f"{fa0_pp} vs {cpu8_pp} tok/s"),
    ("Generation speed-up", ratio(fa0_tg, cpu8_tg), f"{fa0_tg} vs {cpu8_tg} tok/s"),
    ("Hermes turn (GPU)", "125 s", "was >12 min on CPU (never finished)"),
    ("Peak APU temp", f"{tmax} °C" if tmax else "n/a", "fan pinned at full speed"),
]

gen = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
missing = [n for n, r in [("CPU thread scaling", cpu_thr), ("GPU peak", gpu_fa0), ("GPU depth", gpu_depth),
                          ("GPU prompt length", gpu_pp), ("CPU depth", cpu_depth)] if not r]
status = (f'<div class="note" style="border-color:#ea580c"><b>Benchmark in progress</b> — still running: {esc(", ".join(missing))}. This page is regenerated when it finishes.</div>'
          if missing else '<div class="note" style="border-color:#16a34a"><b>Benchmark complete</b> — all five runs finished.</div>')
sysrows = "".join(f"<tr><th>{esc(k)}</th><td>{esc(v)}</td></tr>" for k, v in system.items())

page = f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>PS4 Pro local LLM benchmark — CPU vs GPU</title>
<style>
:root {{ --bg:#f7f7f8; --card:#fff; --fg:#111827; --muted:#6b7280; --border:#e5e7eb; --accent:#2563eb; }}
@media (prefers-color-scheme: dark) {{ :root {{ --bg:#0f1115; --card:#171a21; --fg:#e5e7eb; --muted:#9ca3af; --border:#2a2f3a; --accent:#60a5fa; }} }}
* {{ box-sizing:border-box; }}
body {{ margin:0; background:var(--bg); color:var(--fg); font:15px/1.5 system-ui,-apple-system,Segoe UI,Roboto,sans-serif; }}
main {{ max-width:1080px; margin:0 auto; padding:28px 20px 60px; }}
h1 {{ font-size:26px; margin:0 0 4px; }} h2 {{ font-size:19px; margin:34px 0 10px; }} h3 {{ font-size:15px; margin:22px 0 6px; }}
.muted {{ color:var(--muted); }}
.kpis {{ display:grid; grid-template-columns:repeat(auto-fit,minmax(210px,1fr)); gap:12px; margin:20px 0; }}
.kpi {{ background:var(--card); border:1px solid var(--border); border-radius:12px; padding:14px 16px; }}
.kpi .v {{ font-size:30px; font-weight:700; color:var(--accent); }}
.kpi .l {{ font-size:13px; color:var(--muted); }}
.grid2 {{ display:grid; grid-template-columns:repeat(auto-fit,minmax(460px,1fr)); gap:14px; }}
.card {{ background:var(--card); border:1px solid var(--border); border-radius:12px; padding:14px; }}
svg.chart {{ width:100%; height:auto; }}
svg .ct {{ font-size:14px; font-weight:600; fill:var(--fg); }}
svg .ax {{ font-size:11px; fill:var(--muted); }}
svg .val {{ font-size:10.5px; fill:var(--fg); }}
svg .grid {{ stroke:var(--border); stroke-width:1; }}
table {{ width:100%; border-collapse:collapse; background:var(--card); border:1px solid var(--border); border-radius:10px; overflow:hidden; font-size:13.5px; }}
th, td {{ padding:7px 10px; border-bottom:1px solid var(--border); text-align:left; }}
th {{ font-weight:600; color:var(--muted); }}
.note {{ border-left:3px solid var(--accent); padding:8px 14px; background:var(--card); border-radius:6px; }}
ul {{ padding-left:20px; }}
</style></head><body><main>
<h1>PS4 Pro local LLM benchmark — CPU vs GPU</h1>
<div class="muted">Qwen3-1.7B Q4_K_M · llama.cpp {esc(system.get('llama_commit', '').split(' ')[0][:9])} · Ubuntu 24.04 on PS4 Multiboot · generated {gen}</div>
{status}

<div class="kpis">
{''.join(f'<div class="kpi"><div class="l">{esc(l)}</div><div class="v">{esc(v)}</div><div class="l">{esc(s)}</div></div>' for l, v, s in kpis)}
</div>

<div class="note"><b>Verdict:</b> the patched RADV Vulkan driver turns the PS4 Pro GPU into a usable inference engine.
Prompt reading is about {ratio(fa0_pp, cpu8_pp)} faster and generation about {ratio(fa0_tg, cpu8_tg)} faster than all 8 Jaguar CPU cores,
which cut a full Hermes agent turn from more than 12 minutes to about 2 minutes. Speed falls as the context fills, so long chats get slower.</div>

<h2>Charts</h2>
<div class="grid2">
{''.join(f'<div class="card">{svg}</div>' for _, svg in charts)}
</div>

<h2>Raw results</h2>
{tables}

<h2>System</h2>
<table>{sysrows}
<tr><th>peak GTT (GPU) use during runs</th><td>{gtt_max} MiB</td></tr>
<tr><th>lowest MemAvailable during runs</th><td>{avail_min} MiB</td></tr></table>

<h2>Method and caveats</h2>
<ul>
<li>Tool: <code>llama-bench</code> with JSON output; pp = prompt processing (reading), tg = token generation (writing). Repetitions: 1–3 per test as listed.</li>
<li>GPU: Mesa 26.3.1 RADV with the PS4 three-fix patch (no FLAT, split 128-bit LDS, GFX queue only), <code>GGML_VK_PREFER_HOST_MEMORY=1</code>, all layers on the GPU.</li>
<li>"Production" = the live server config: flash attention on, KV cache q8_0 keys / q4_0 values, required to fit Hermes' 64K context in the shared 5.7 GiB.</li>
<li>CPU and GPU share one memory pool. The model server was stopped during the run and the fan was pinned at full speed.</li>
<li>Hermes numbers come from live runs, not llama-bench: GPU turn 125 s (14,947-token prompt read at 137 tok/s, reply at 19.8 tok/s); the CPU turn was interrupted after reading 8,192 tokens in 424 s.</li>
<li>Single console, single session. Treat ±5–10% differences as noise.</li>
</ul>
</main></body></html>"""

with open(OUT, "w") as f:
    f.write(page)
print("wrote", OUT, len(page), "bytes,", len(charts), "charts")
