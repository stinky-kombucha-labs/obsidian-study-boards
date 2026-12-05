"""Build an Obsidian canvas board from a JSON spec.

    python -m boardkit.build examples/ntfs/board.json out/NTFS.canvas

See docs/spec.md for the spec format.
"""
import argparse
import json
import re
import sys

from .canvas import Canvas, GRAY, NUM, color, text_height

FRAME_GAP = 150      # between two frames
PART_GAP = 400       # between two parts
COLUMN_GAP = 600     # between two columns of a part
HEADER_GAP = 330     # between a column header and its first frame
BLOCK_GAP = 110      # between two blocks inside a frame
EDIT_NOTE = "\n**🔧 Edit the pink parts to fit your case.**"


def _code_span(code):
    return f"`` {code} ``" if "`" in code else f"`{code}`"


class Builder:
    def __init__(self, spec):
        self.spec = spec
        self.aspect = spec.get("images", {})
        self._n = 0

    def canvas(self):
        return Canvas(self.aspect)

    def auto_id(self, prefix):
        self._n += 1
        return f"{prefix}-{self._n}"

    def card(self, c, d, x, y, w=560):
        return c.text(d["id"], d["text"], x, y, d.get("w", w), d.get("color"), d.get("h"))

    def add_edge(self, c, e):
        sides = tuple(e["sides"]) if e.get("sides") else None
        c.edge(e["from"], e["to"], e.get("label"), e.get("color"), e.get("arrow", True), sides)

    # ------------------------------------------------------------ blocks
    def row_block(self, c, b, x0, y0):
        """Cards left to right; each card may carry a stack of cards under it."""
        gap, x, tops, ids = b.get("gap", 80), x0, [], []
        for i, d in enumerate(b["row"]):
            if i:
                x += d.get("dx", gap)
            w = d.get("w", 560)
            yb = y0 + self.card(c, d, x, y0, w)
            tops.append(d["id"])
            ids.append(d["id"])
            colw, above = w, d["id"]
            for bd in d.get("below", []):
                yb += bd.get("dy", 100)
                bw = bd.get("w", w)
                yb += self.card(c, bd, x, yb, bw)
                ids.append(bd["id"])
                if bd.get("link") == "up":
                    c.edge(bd["id"], above, bd.get("label"), bd.get("link_color", bd.get("color")))
                elif bd.get("link") == "down":
                    c.edge(above, bd["id"], bd.get("label"), bd.get("link_color", GRAY))
                colw, above = max(colw, bw), bd["id"]
            x += colw
        chain = b.get("chain")
        if chain:
            labels = chain if isinstance(chain, list) else [None] * len(tops)
            for (a, z), lab in zip(zip(tops, tops[1:]), labels):
                c.edge(a, z, lab, b.get("chain_color", GRAY), sides=("right", "left"))
        return ids

    def command_block(self, c, b, x0, y0):
        """concept cards → the command → one card per line → its pieces ①②③ → result → what to change / check."""
        WA, WB = b.get("concept_w", 520), b.get("w", 760)
        PW, PG = b.get("piece_w", 360), 60
        WC = b.get("case_w", 560)
        cid, lang = b["id"], b.get("lang", "powershell")
        ids, y = [], y0
        for d in b.get("concepts", []):
            y += self.card(c, d, x0, y, WA) + 50
            ids.append(d["id"])
        concepts = list(ids)
        for a, z in zip(concepts, concepts[1:]):
            c.edge(a, z, None, GRAY, arrow=False, sides=("bottom", "top"))
        has_edit = any(p.get("edit") for ln in b["lines"] for p in ln.get("pieces", []))
        xB = x0 + (WA + 180 if concepts else 0)
        c.text(cid, f"### {b['title']}\n```{lang}\n{b['code']}\n```" + (EDIT_NOTE if has_edit else ""),
               xB, y0, WB, b.get("color", "yellow"))
        ids.append(cid)
        if concepts:
            first = b["concepts"][0]
            if color(first.get("color")) == color("red"):
                c.edge(concepts[0], cid, None, "red", sides=("right", "left"))
            else:
                c.edge(concepts[0], cid, b.get("link", "check it"), GRAY, sides=("right", "left"))
        longest = max(len(part) for ln in b["lines"] for part in ln["code"].split("\n"))
        LW = max(420, min(820, int(longest * 8.6 + 110)))
        xC = xB + WB + 220
        xP = xC + LW + 90
        y, prevl, n, num = y0, None, 0, {}
        for i, ln in enumerate(b["lines"]):
            lid = f"{cid}_l{i + 1}"
            pieces = ln.get("pieces", [])
            lcol = "pink" if any(p.get("edit") for p in pieces) else "yellow"
            hs = [c.text(lid, f"```{ln.get('lang', lang)}\n{ln['code']}\n```", xC, y, LW, lcol)]
            ids.append(lid)
            if prevl:
                c.edge(prevl, lid, None, "yellow", sides=("bottom", "top"))
            else:
                c.edge(cid, lid, "line by line", "yellow", sides=("right", "left"))
            prev = lid
            for j, p in enumerate(pieces):
                tid = f"{cid}_p{n + 1}"
                head = f"{NUM[n]} {_code_span(p['code'])}" + (f" {p['name']}" if p.get("name") else "")
                if p.get("edit"):
                    txt, col = f"### 🔧 {head}\n**{p['edit']}**\n\n{p['text']}", "pink"
                else:
                    txt, col = f"### {head}\n{p['text']}", "yellow"
                hs.append(c.text(tid, txt, xP + j * (PW + PG), y, PW, col))
                c.edge(prev, tid, None, "yellow", sides=("right", "left"))
                ids.append(tid)
                prev = tid
                num.setdefault(p["code"], f"piece {NUM[n]}")
                n += 1
            y += max(hs) + 80
            prevl = lid
        rid, RW = f"{cid}_result", max(LW, 700)
        c.text(rid, b["result"], xC, y, RW, "green")
        c.edge(prevl, rid, None, "green", sides=("bottom", "top"))
        ids.append(rid)
        rows = {}
        for i, cs in enumerate(b.get("cases", [])):
            rows.setdefault(cs.get("row", 0), []).append((f"{cid}_case{i + 1}", cs))
        yrow = y
        for r in sorted(rows):
            hs, prev = [], rid
            for j, (kid, cs) in enumerate(rows[r]):
                text = re.sub(r"\{piece:([^}]+)\}", lambda m: num.get(m.group(1), m.group(0)), cs["text"])
                change = cs.get("kind") == "change"
                hs.append(c.text(kid, text, xC + RW + 190 + j * (WC + 230), yrow, WC, "pink" if change else None,
                                 text_height(text, WC, self.aspect) + 24))
                c.edge(prev, kid, cs.get("when"), "pink" if change else GRAY, sides=("right", "left"))
                ids.append(kid)
                prev = kid
            yrow += max(hs) + 90
        return ids

    # ------------------------------------------------------------ frames and parts
    def frame(self, f):
        c, y = self.canvas(), 0
        for b in f["blocks"]:
            x = b.get("x", 0) + (c.pos[b["under"]][0] if b.get("under") else 0)
            y0 = y + b.get("dy", 0)
            ids = self.command_block(c, b["command"], x, y0) if "command" in b else self.row_block(c, b, x, y0)
            y = c.bottom(*ids) + BLOCK_GAP
        for e in f.get("edges", []):
            self.add_edge(c, e)
        if f.get("label"):
            c.group(f.get("id") or self.auto_id("frame"), f["label"], [n["id"] for n in c.nodes], f.get("color"))
        return c, f.get("anchor")

    def part_stack(self, p):
        c, y = self.canvas(), 0
        for f in p["frames"]:
            s, anchor = self.frame(f)
            x0, y0, x1, y1 = s.bbox()
            cx = s.pos[anchor][0] + s.pos[anchor][2] / 2 if anchor else (x0 + x1) / 2
            c.paste(s, -cx, y - y0)
            y += y1 - y0 + FRAME_GAP
        return c

    def part_columns(self, p):
        bodies = []
        for col in p["columns"]:
            body, y = self.canvas(), 0
            for f in col.get("frames", []):
                s, _ = self.frame(f)
                x0, y0, x1, y1 = s.bbox()
                body.paste(s, -x0, y - y0)
                y += y1 - y0 + FRAME_GAP
            for d in col.get("footer", []):
                y += self.card(body, d, 0, y, 900) + 80
            bodies.append(body)
        widths = [b.bbox()[2] - b.bbox()[0] for b in bodies]
        hw = [min(w, col["header"].get("w", 1500)) for w, col in zip(widths, p["columns"])]
        H = max(text_height(col["header"]["text"], w, self.aspect) for w, col in zip(hw, p["columns"]))
        c, x = self.canvas(), 0
        for col, body, w, cw in zip(p["columns"], bodies, widths, hw):
            cc = self.canvas()
            hd = col["header"]
            cc.text(hd["id"], hd["text"], 0, 0, cw, col.get("color"), H)
            top = cc.bbox()
            cc.paste(body, 0, H + HEADER_GAP - body.bbox()[1])
            inner = [i for i in cc.top_ids() if i != hd["id"]]
            gid = cc.group(col.get("id") or self.auto_id("column"), col.get("label", ""), inner, col.get("color"))
            cc.edge(hd["id"], gid, None, col.get("color"), arrow=False, sides=("bottom", "top"))
            c.paste(cc, x - top[0], 0)
            x += max(w, cw) + COLUMN_GAP
        return c

    def part(self, p):
        c = self.part_columns(p) if p.get("columns") else self.part_stack(p)
        if p.get("label"):
            c.group(p.get("id") or self.auto_id("part"), p["label"], c.top_ids(), p.get("color"))
        return c

    def board(self):
        parts = [self.part(p) for p in self.spec["parts"]]
        c = self.canvas()
        c.text("title", self.spec["title"], -820, 0, 1640)
        if self.spec.get("legend"):
            c.text("legend", self.spec["legend"], 900, 0, 760)
        y = c.bottom(*[i for i in ("title", "legend") if i in c.pos]) + 300
        for s in parts:
            x0, y0, x1, y1 = s.bbox()
            c.paste(s, -(x0 + x1) / 2, y - y0)
            y += y1 - y0 + PART_GAP
        for e in self.spec.get("edges", []):
            self.add_edge(c, e)
        return c


def build(spec, out_path, keep_user_cards=True):
    return Builder(spec).board().save(out_path, keep_user_cards)


def main(argv=None):
    ap = argparse.ArgumentParser(description="Build an Obsidian canvas board from a JSON spec.")
    ap.add_argument("spec", help="board spec (JSON)")
    ap.add_argument("out", help="where to write the .canvas")
    ap.add_argument("--fresh", action="store_true", help="drop cards the person added in Obsidian")
    a = ap.parse_args(argv)
    spec = json.load(open(a.spec, encoding="utf-8"))
    rep = build(spec, a.out, keep_user_cards=not a.fresh)
    print(f"{a.out}: {rep['cards']} cards, {rep['arrows']} arrows, {rep['size']} px, "
          f"kept {rep['kept_user_cards']} of your own cards")
    print("problems: " + ("none" if not rep["problems"] else "\n  " + "\n  ".join(rep["problems"])))
    return 1 if rep["problems"] else 0


if __name__ == "__main__":
    sys.exit(main())
