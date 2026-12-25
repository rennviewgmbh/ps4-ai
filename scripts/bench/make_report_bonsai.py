#!/usr/bin/env python3
"""Bonsai-2-9B benchmark page in the same style as the Qwen3-1.7B report.
Reuses make_report.py's loaders and SVG helpers (Qwen data = reference lines).
Usage: make_report_bonsai.py <qwen_results_dir> <bonsai_compare_dir> <out.html>"""
import html, json, os, re, sys
from datetime import datetime, timezone

QDIR, BDIR, OUT = sys.argv[1], sys.argv[2], sys.argv[3]
BONSAI_OUT = OUT
src = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "make_report.py")).read()
head = src.split("# ---------- charts ----------")[0]
sys.argv = [sys.argv[0], QDIR, "/dev/null"]
exec(head)  # defines load/pick/ts/ratio/esc/bar_chart/line_chart, Qwen rows: gpu_fa0, gpu_depth, gpu_pp, system
exec(re.search(r"def rows_table\(.*?\n    return \"\\n\".join\(h\)\n", src, re.S).group(0))

def bload(name):
    try:
        return json.load(open(os.path.join(BDIR, name + ".json")))
    except (OSError, json.JSONDecodeError):
        return []

b_fa0, b_depth, b_pp = bload("bonsai_fa0"), bload("bonsai_prod_depth"), bload("bonsai_prod_pp")

def parse_code(path):
    out = {}
    try:
        for line in open(path):
            m = re.match(r"\S+\s+(\w+)\s+(\d+)/(\d+)\s+(\S+) tok\s+([\d.]+)s\s*(.*)", line)
            if m:
                out[m.group(1)] = dict(p=int(m.group(2)), n=int(m.group(3)), tok=m.group(4), s=float(m.group(5)), note=m.group(6).strip())
            m = re.match(r"\S+\s+TOTAL\s+(\d+)/(\d+)", line)
            if m:
                out["TOTAL"] = dict(p=int(m.group(1)), n=int(m.group(2)))
    except OSError:
        pass
    return out

cb, cq = parse_code(os.path.join(BDIR, "code_bonsai.txt")), parse_code(os.path.join(BDIR, "code_qwen.txt"))
bsum = {}
try:
    for line in open(os.path.join(BDIR, "summary.txt")):
        if "=" in line:
            k, v = line.split("=", 1); bsum[k.strip()] = v.strip()
except OSError:
    pass

b_pk_pp = ts(b_fa0, n_prompt=512, n_gen=0); b_pk_tg = ts(b_fa0, n_prompt=0, n_gen=128)
b_lv_pp = ts(b_depth, n_prompt=512, n_gen=0, n_depth=0); b_lv_tg = ts(b_depth, n_prompt=0, n_gen=128, n_depth=0)
q_pk_pp = ts(gpu_fa0, n_prompt=512, n_gen=0); q_pk_tg = ts(gpu_fa0, n_prompt=0, n_gen=128)
q_lv_pp = ts(gpu_depth, n_prompt=512, n_gen=0, n_depth=0); q_lv_tg = ts(gpu_depth, n_prompt=0, n_gen=128, n_depth=0)

depths = sorted({r["n_depth"] for r in b_depth} | {r["n_depth"] for r in gpu_depth})
kfmt = lambda x: f"{x // 1024}K" if x >= 1024 else str(x)
def dser(rows, kind):
    return [ts(rows, n_prompt=512, n_gen=0, n_depth=d) if kind == "pp" else ts(rows, n_prompt=0, n_gen=128, n_depth=d) for d in depths]
b16_pp, b16_tg = ts(b_depth, n_prompt=512, n_gen=0, n_depth=16384), ts(b_depth, n_prompt=0, n_gen=128, n_depth=16384)
q16_pp = ts(gpu_depth, n_prompt=512, n_gen=0, n_depth=16384)
drop = lambda a, b: f"−{100 - 100 * b / a:.0f}%" if a and b else "n/a"

charts = []
charts.append(bar_chart("Bonsai-2-9B — peak vs live 64K settings (Qwen3-1.7B for reference)",
    ["Prompt reading (pp512)", "Text generation (tg128)"],
    [("Bonsai peak (fa off, f16 KV)", [b_pk_pp, b_pk_tg]),
     ("Bonsai live 64K (fa on, q8 KV)", [b_lv_pp, b_lv_tg]),
     ("Qwen3-1.7B live 64K", [q_lv_pp, q_lv_tg])]))
charts.append(line_chart("Prompt reading as the context fills (pp512 at depth)", depths,
    [("Qwen3-1.7B (reference)", dser(gpu_depth, "pp")), ("Bonsai-2-9B", dser(b_depth, "pp"))],
    "tokens already in context", xfmt=kfmt))
charts.append(line_chart("Generation as the context fills (tg128 at depth)", depths,
    [("Qwen3-1.7B (reference)", dser(gpu_depth, "tg")), ("Bonsai-2-9B", dser(b_depth, "tg"))],
    "tokens already in context", xfmt=kfmt))
pps = sorted({r["n_prompt"] for r in b_pp})
charts.append(line_chart("Bonsai prompt reading vs prompt length (live config)", pps,
    [("Bonsai-2-9B", [ts(b_pp, n_prompt=p, n_gen=0) for p in pps])], "prompt tokens"))
tasks = [("intervals", "Merge intervals"), ("expr", "Expression parser"), ("lru", "LRU cache")]
charts.append(bar_chart("Coding test — points per task (Bonsai vs Qwen3-1.7B)", [t for _, t in tasks] + ["Total (of 32)"],
    [("Bonsai-2-9B", [cb.get(k, {}).get("p") for k, _ in tasks] + [cb.get("TOTAL", {}).get("p")]),
     ("Qwen3-1.7B", [cq.get(k, {}).get("p") for k, _ in tasks] + [cq.get("TOTAL", {}).get("p")])], unit="points"))
charts.append(bar_chart("Memory with the 64K context (GPU GTT, GiB)", ["GPU memory used", "Left for the system"],
    [("Bonsai-2-9B", [3.79, 1.5]), ("Qwen3-1.7B", [4.4, 0.9])], unit="GiB"))

def coding_table():
    h = ["<h3>Coding test (published PS4 test, temperature 0, thinking off)</h3><table><tr><th>Task</th><th>Bonsai-2-9B</th><th>Tokens</th><th>Time</th><th>Qwen3-1.7B</th><th>Notes</th></tr>"]
    notes = {"intervals": "Bonsai copies the input; Qwen modified it (forbidden), failing 2 checks",
             "expr": "Bonsai: no +/− loop at top level, so '1 + 2' returns 1. Qwen: crashed (UnboundLocalError)",
             "lru": "Both correct; Bonsai uses a list (O(n) per operation)"}
    for k, label in tasks:
        b, q = cb.get(k, {}), cq.get(k, {})
        h.append(f"<tr><td>{esc(label)}</td><td><b>{b.get('p','?')}/{b.get('n','?')}</b></td><td>{esc(b.get('tok','?'))}</td><td>{b.get('s','?')} s</td><td>{q.get('p','?')}/{q.get('n','?')}</td><td>{esc(notes[k])}</td></tr>")
    h.append(f"<tr><td><b>Total</b></td><td><b>{cb.get('TOTAL',{}).get('p')}/32</b></td><td></td><td></td><td><b>{cq.get('TOTAL',{}).get('p')}/32</b></td><td>Bonsai matches its published PS4 Pro score</td></tr></table>")
    return "\n".join(h)

tables = "\n".join([coding_table(),
    rows_table("Bonsai — flash attention off, f16 KV (peak)", b_fa0),
    rows_table("Bonsai — live 64K config across context depth", b_depth),
    rows_table("Bonsai — prompt length scaling", b_pp)])

kpis = [
    ("Coding test", f"{cb.get('TOTAL',{}).get('p')}/32", f"Qwen3-1.7B: {cq.get('TOTAL',{}).get('p')}/32"),
    ("Writing speed (live)", f"{b_lv_tg} tok/s", f"Qwen3-1.7B: {q_lv_tg} tok/s"),
    ("Reading slowdown 0→16K", drop(b_lv_pp, b16_pp), f"Qwen3-1.7B: {drop(q_lv_pp, q16_pp)}"),
    ("GPU memory, 64K context", "3.79 GiB", "Qwen3-1.7B: 4.4 GiB"),
]
gen = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
sysinfo = [("Model", "Ternary-Bonsai-2-9B-PQ2_0.gguf — 2.24 GiB, 8.95B params, 2.13 bits/weight, SHA-256 7a89ab48…23f9"),
           ("Base / licence", "Qwen3.5-9B hybrid (8 of 32 layers full attention) / Apache-2.0"),
           ("Engine", "PrismML llama.cpp fork f702476 (Vulkan, ternary shaders)"),
           ("GPU", system.get("deviceName", "AMD GL-B1 (RADV KAVERI)") + " · " + system.get("driverInfo", "Mesa 26.3.1") + " · PCI 0x9924"),
           ("Kernel", system.get("kernel", "")), ("CPU", system.get("cpu", "")),
           ("GTT total", system.get("gtt_total_mib", "") + " MiB"),
           ("GPU errors", f"start {bsum.get('gpu_trouble_start','?')}, end {bsum.get('gpu_trouble_end','?')}")]
sysrows = "".join(f"<tr><th>{esc(k)}</th><td>{esc(v)}</td></tr>" for k, v in sysinfo)

page = f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>PS4 Pro local LLM benchmark — Ternary-Bonsai-2-9B</title>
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
th, td {{ padding:7px 10px; border-bottom:1px solid var(--border); text-align:left; vertical-align:top; }}
th {{ font-weight:600; color:var(--muted); }}
.note {{ border-left:3px solid var(--accent); padding:8px 14px; background:var(--card); border-radius:6px; margin-top:10px; }}
ul {{ padding-left:20px; }}
</style></head><body><main>
<h1>PS4 Pro local LLM benchmark — Ternary-Bonsai-2-9B</h1>
<div class="muted">Ternary-Bonsai-2-9B PQ2_0 · PrismML llama.cpp f702476 · Ubuntu 24.04 on PS4 Multiboot · PS4 GPU via patched RADV · generated {gen}</div>
<div class="note" style="border-color:#16a34a"><b>Benchmark complete</b> — coding test and all three speed runs finished with {bsum.get('gpu_trouble_end','0')} GPU errors.</div>

<div class="kpis">
{''.join(f'<div class="kpi"><div class="l">{esc(l)}</div><div class="v">{esc(v)}</div><div class="l">{esc(s)}</div></div>' for l, v, s in kpis)}
</div>

<div class="note"><b>Verdict:</b> Bonsai-2-9B is the best coder that fits this PS4: {cb.get('TOTAL',{}).get('p')}/32 against {cq.get('TOTAL',{}).get('p')}/32 for Qwen3-1.7B,
with a full 64K context in less memory. It is slower: about {b_lv_tg} tok/s writing and {b_lv_pp} tok/s reading, roughly 3× and 4× below Qwen at an empty context.
The gap narrows in long chats: Bonsai loses only {drop(b_lv_pp, b16_pp)} of its reading speed by 16K tokens (Qwen loses {drop(q_lv_pp, q16_pp)}).</div>

<h2>Charts</h2>
<div class="grid2">
{''.join(f'<div class="card">{svg}</div>' for svg in charts)}
</div>

<h2>Raw results</h2>
{tables}

<h2>System</h2>
<table>{sysrows}</table>

<h2>Method and caveats</h2>
<ul>
<li>Speed: <code>llama-bench</code> with JSON output, all layers on the GPU, <code>GGML_VK_PREFER_HOST_MEMORY=1</code>, 4 CPU threads; pp = prompt reading, tg = writing. Runs: peak 3×, depth sweep 1× per depth, prompt length 2×.</li>
<li>"Live 64K" = the server config: flash attention on, q8_0 KV cache, 64K context, 1 slot. Bonsai needs no rope scaling (native 262K context).</li>
<li>Coding: the published PS4 coding test (<code>codetest.py</code>), temperature 0, thinking off, 3 tasks with hidden unit tests (32 points), run against each model's live server.</li>
<li>Qwen3-1.7B reference numbers come from the earlier run on the same console (llama.cpp 7b923e6, mainline).</li>
<li>Not included: temperatures (not logged in this run) and CPU-only numbers (no CPU build of the PrismML fork). Memory figures are from the live server, not llama-bench.</li>
<li>Single console, single session. Treat ±5–10% differences as noise.</li>
</ul>
</main></body></html>"""

with open(BONSAI_OUT, "w") as f:
    f.write(page)
print("wrote", BONSAI_OUT, len(page), "bytes,", len(charts), "charts")
