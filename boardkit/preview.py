"""Render a .canvas into a standalone HTML page in Obsidian's dark style, check text fit, take screenshots.

    python -m boardkit.preview board.canvas board.html            # HTML only
    python -m boardkit.preview board.canvas board.html --check    # + list cards whose text doesn't fit
    python -m boardkit.preview board.canvas board.html --png shot.png --zoom 0.12
    python -m boardkit.preview board.canvas board.html --png part.png --zoom 0.4 --at 4800,5200 --size 1600x1000

--check and --png drive a headless Chrome or Edge (set CHROME=/path/to/chrome if it isn't found).
The renderer is an approximation of Obsidian, good enough to spot overflow and messy arrows.
"""
import argparse
import html
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile

PALETTE = {"1": "#fb464c", "2": "#e9973f", "3": "#e0de71", "4": "#44cf6e", "5": "#53dfdd", "6": "#a882ff"}
DEFAULT = "#7a7a7a"


def _col(c):
    return PALETTE.get(c, c) if c else DEFAULT


def _inline(s):
    s = html.escape(s, quote=False)
    s = re.sub(r"!\[\[[^\]]*\]\]", "", s)
    codes = []

    def hold(m):
        codes.append(m.group(1))
        return f"\x00{len(codes) - 1}\x00"
    s = re.sub(r"`([^`]+)`", hold, s)            # code spans first, like Obsidian
    s = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", s)
    s = re.sub(r"(?<!\w)\*(?!\s)(.+?)(?<!\s)\*(?!\w)", r"<i>\1</i>", s)
    s = re.sub(r"\[\[([^\]|]+)(\|[^\]]*)?\]\]", r'<span class="ln">\1</span>', s)
    return re.sub(r"\x00(\d+)\x00", lambda m: f"<code>{codes[int(m.group(1))]}</code>", s)


def _md(t):
    t = re.sub(r"<code>(.*?)</code>", lambda m: "`" + html.unescape(m.group(1)) + "`", t).replace("\\$", "$")
    t = re.sub(r"`` (.+?) ``", lambda m: "`" + m.group(1) + "`", t)
    out, code, table = [], None, None
    for line in t.split("\n"):
        if line.startswith("```"):
            if code is None:
                code = []
            else:
                out.append("<pre>" + html.escape("\n".join(code)) + "</pre>")
                code = None
            continue
        if code is not None:
            code.append(line)
            continue
        if line.startswith("|"):
            if not set(line) <= set("|-: "):
                table = table or []
                cells = [_inline(x.strip()) for x in line.strip().strip("|").split("|")]
                table.append("<tr>" + "".join(f"<td>{x}</td>" for x in cells) + "</tr>")
            continue
        if table is not None:
            out.append("<table>" + "".join(table) + "</table>")
            table = None
        m = re.match(r"!\[[^\]]*\|(\d+)\]\(([^)]+)\)", line)
        if m:
            out.append(f'<img src="{html.escape(m.group(2))}" width="{m.group(1)}">')
            continue
        h = re.match(r"(#{1,6}) (.*)", line)
        if h:
            out.append(f"<h{len(h.group(1))}>{_inline(h.group(2))}</h{len(h.group(1))}>")
            continue
        out.append(f"<p>{_inline(line)}</p>" if line.strip() else '<div class="sp"></div>')
    if table is not None:
        out.append("<table>" + "".join(table) + "</table>")
    return "\n".join(out)


def render(canvas_path, html_path):
    cv = json.load(open(canvas_path, encoding="utf-8"))
    nodes = cv["nodes"]
    mx = min(n["x"] for n in nodes) - 80
    my = min(n["y"] for n in nodes) - 80
    W = max(n["x"] + n["width"] for n in nodes) - mx + 80
    H = max(n["y"] + n["height"] for n in nodes) - my + 80
    pos = {n["id"]: n for n in nodes}
    groups, cards, paths, labels, markers = [], [], [], [], {}
    for n in nodes:
        c = _col(n.get("color"))
        st = f'left:{n["x"] - mx}px;top:{n["y"] - my}px;width:{n["width"]}px;height:{n["height"]}px;--c:{c}'
        if n["type"] == "group":
            groups.append(f'<div class="g" style="{st}"><span>{html.escape(n.get("label", ""))}</span></div>')
        else:
            cards.append(f'<div class="n" id="{html.escape(n["id"])}" style="{st}"><div class="in">'
                         f'{_md(n.get("text", ""))}</div></div>')

    def side(n, s):
        x, y, w, h = n["x"] - mx, n["y"] - my, n["width"], n["height"]
        return {"top": (x + w / 2, y, 0, -1), "bottom": (x + w / 2, y + h, 0, 1),
                "left": (x, y + h / 2, -1, 0), "right": (x + w, y + h / 2, 1, 0)}[s]

    for e in cv["edges"]:
        if e["fromNode"] not in pos or e["toNode"] not in pos:
            continue
        ax, ay, adx, ady = side(pos[e["fromNode"]], e["fromSide"])
        bx, by, bdx, bdy = side(pos[e["toNode"]], e["toSide"])
        d = max(60, min(260, (abs(bx - ax) + abs(by - ay)) / 3))
        c = _col(e.get("color")) if e.get("color") else "#9a9a9a"
        mid = "m" + re.sub(r"\W", "", c)
        markers[mid] = c
        end = "" if e.get("toEnd") == "none" else f' marker-end="url(#{mid})"'
        p = (ax, ay), (ax + adx * d, ay + ady * d), (bx + bdx * d, by + bdy * d), (bx, by)
        paths.append(f'<path d="M{p[0][0]},{p[0][1]} C{p[1][0]},{p[1][1]} {p[2][0]},{p[2][1]} {p[3][0]},{p[3][1]}" '
                     f'stroke="{c}" stroke-width="4" fill="none"{end}/>')
        if e.get("label"):
            lx = (p[0][0] + 3 * p[1][0] + 3 * p[2][0] + p[3][0]) / 8
            ly = (p[0][1] + 3 * p[1][1] + 3 * p[2][1] + p[3][1]) / 8
            t = html.escape(e["label"])
            labels.append(f'<div class="el" style="left:{lx}px;top:{ly}px">{t}</div>')
    defs = "".join(f'<marker id="{k}" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="4" markerHeight="4" '
                   f'orient="auto-start-reverse"><path d="M0,0 L10,5 L0,10 z" fill="{v}"/></marker>'
                   for k, v in markers.items())
    doc = f"""<!DOCTYPE html><html><head><meta charset="utf-8"><title>{html.escape(os.path.basename(canvas_path))}</title>
<style>
body{{margin:0;background:#1e1e1e;font-family:Inter,"Segoe UI",system-ui,sans-serif;color:#dadada}}
#w{{position:relative;width:{W}px;height:{H}px;transform-origin:0 0;
background-image:radial-gradient(#3a3a3a 1.2px,transparent 1.2px);background-size:28px 28px}}
.g{{position:absolute;box-sizing:border-box;border:3px solid var(--c);border-radius:14px;
background:color-mix(in srgb,var(--c) 7%,transparent)}}
.g span{{position:absolute;top:-46px;left:0;background:color-mix(in srgb,var(--c) 85%,#000);color:#111;
padding:4px 14px;border-radius:8px;font-size:24px;font-weight:600;white-space:nowrap}}
.n{{position:absolute;box-sizing:border-box;border:3px solid var(--c);border-radius:10px;
background:color-mix(in srgb,var(--c) 12%,#262626);overflow:hidden;font-size:16px;line-height:1.5}}
.n .in{{padding:2px 22px 6px}}
.n p{{margin:0}} .n .sp{{height:12px}}
.n h1{{font-size:2em;margin:10px 0 6px}} .n h2{{font-size:1.6em;margin:10px 0 6px}}
.n h3{{font-size:1.2em;margin:10px 0 6px;color:#f2f2f2}}
.n pre{{background:#151515;border-radius:6px;padding:8px 12px;font:14px/1.45 Consolas,"JetBrains Mono",monospace;
white-space:pre-wrap;margin:6px 0;color:#e6db74}}
.n code{{font:14px Consolas,monospace;background:#151515;border-radius:4px;padding:1px 5px;color:#f0a0d8}}
.n b{{color:#fff}} .n .ln{{color:#a882ff;text-decoration:underline}}
.n table{{border-collapse:collapse;margin:6px 0}} .n td{{border:1px solid #555;padding:2px 10px}}
.n.over{{outline:8px solid #ff0040}}
.el{{position:absolute;transform:translate(-50%,-50%);background:#1e1e1e;color:#cfcfcf;font-size:17px;
padding:1px 8px;border-radius:6px;white-space:nowrap}}
svg{{position:absolute;left:0;top:0;overflow:visible}}
</style></head><body><div id="w">{''.join(groups)}
<svg width="{W}" height="{H}"><defs>{defs}</defs>{''.join(paths)}</svg>{''.join(cards)}{''.join(labels)}</div>
<pre id="report" style="display:none"></pre>
<script>
const over=[...document.querySelectorAll('.n')].map(n=>[n.id,n.scrollHeight-n.clientHeight]).filter(x=>x[1]>4);
over.forEach(x=>document.getElementById(x[0]).classList.add('over'));
document.getElementById('report').textContent='REPORT '+JSON.stringify(over);
const q=location.hash.slice(1).split(','),z=+(q[0]||0),tx=+(q[1]||0),ty=+(q[2]||0);
if(z){{document.getElementById('w').style.transform='scale('+z+') translate('+(-tx)+'px,'+(-ty)+'px)';
document.body.style.overflow='hidden';}}
</script></body></html>"""
    with open(html_path, "w", encoding="utf-8") as f:
        f.write(doc)
    return mx, my, W, H


def find_browser():
    env = os.environ.get("CHROME")
    cands = [env] if env else []
    cands += [r"C:\Program Files\Google\Chrome\Application\chrome.exe",
              r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
              r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
              r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
              "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
              shutil.which("google-chrome") or "", shutil.which("chromium") or "", shutil.which("chromium-browser") or ""]
    for c in cands:
        if c and os.path.exists(c):
            return c
    sys.exit("No Chrome or Edge found. Set CHROME=/path/to/chrome.")


def _run(args):
    prof = tempfile.mkdtemp(prefix="boardkit-chrome-")
    try:
        return subprocess.run([find_browser(), "--headless=new", "--disable-gpu", "--hide-scrollbars",
                               f"--user-data-dir={prof}", "--virtual-time-budget=8000"] + args,
                              capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=180)
    finally:
        shutil.rmtree(prof, ignore_errors=True)


def _url(html_path, frag=""):
    return "file:///" + os.path.abspath(html_path).replace("\\", "/") + (f"#{frag}" if frag else "")


def check(html_path):
    """Return [(card id, pixels of text that don't fit)]."""
    out = _run(["--dump-dom", _url(html_path)]).stdout
    m = re.search(r"REPORT (\[.*?\])\s*</pre>", out, re.S)
    return json.loads(m.group(1)) if m else None


def shot(html_path, png, zoom, at=(0, 0), size=(1600, 1000)):
    _run([f"--window-size={size[0]},{size[1]}", f"--screenshot={os.path.abspath(png)}",
          _url(html_path, f"{zoom},{at[0]},{at[1]}")])
    return png


def main(argv=None):
    ap = argparse.ArgumentParser(description="Preview an Obsidian canvas as HTML; check text fit; take screenshots.")
    ap.add_argument("canvas")
    ap.add_argument("html")
    ap.add_argument("--check", action="store_true", help="list cards whose text doesn't fit")
    ap.add_argument("--png", help="screenshot file")
    ap.add_argument("--zoom", type=float, default=0.12)
    ap.add_argument("--at", default="0,0", help="top-left corner in preview pixels, e.g. 4800,5200")
    ap.add_argument("--size", default="1600x1000", help="screenshot size, e.g. 1600x1000")
    a = ap.parse_args(argv)
    mx, my, W, H = render(a.canvas, a.html)
    print(f"{a.html}: {W}x{H} px (canvas x {mx} → 0, y {my} → 0)")
    if a.check:
        over = check(a.html)
        print("text doesn't fit: " + ("none" if not over else ", ".join(f"{i} (+{p}px)" for i, p in over)))
    if a.png:
        at = tuple(int(v) for v in a.at.split(","))
        size = tuple(int(v) for v in a.size.lower().split("x"))
        print("screenshot:", shot(a.html, a.png, a.zoom, at, size))


if __name__ == "__main__":
    main()
