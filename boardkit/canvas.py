"""A small JSON Canvas writer with size estimates, auto-routed arrows and layout checks."""
import json
import math
import os
import re

from .mdsafe import safe

COLORS = {"red": "1", "orange": "2", "yellow": "3", "green": "4", "cyan": "5", "purple": "6",
          "pink": "#ff4fd8", "gray": "#8a8a8a", "grey": "#8a8a8a", "none": None, "": None, None: None}
GRAY = COLORS["gray"]
NUM = "①②③④⑤⑥⑦⑧⑨⑩⑪⑫⑬⑭⑮⑯⑰⑱⑲⑳㉑㉒㉓㉔㉕"
OBSIDIAN_ID = re.compile(r"^[0-9a-f]{16}$")   # ids Obsidian gives to cards and arrows a person adds


def color(c):
    """Accept a name (red, pink…), an Obsidian color number "1".."6" or a hex value."""
    return COLORS.get(c, c)


def text_height(text, width, aspect=None):
    """Estimate how tall Obsidian draws a markdown card of this width (a little generous on purpose)."""
    aspect = aspect or {}
    h, in_code = 34, False
    for line in text.split("\n"):
        if line.startswith("```"):
            h += 0 if in_code else 28
            in_code = not in_code
            continue
        if in_code:
            h += 23 * max(1, math.ceil(len(line) / ((width - 70) / 8.6)))
            continue
        m = re.match(r"!\[[^\]]*\|(\d+)\]\(([^)]+)\)", line)
        if m:
            h += int(int(m.group(1)) * aspect.get(m.group(2), 0.5)) + 12
            continue
        if not line.strip():
            h += 12
            continue
        if line.startswith("|"):
            h += 0 if set(line) <= set("|-: ") else 32
            continue
        plain = re.sub(r"!\[\[[^\]]*\]\]", "###", line).replace("**", "").replace("`", "").replace("*", "")
        lvl = len(plain) - len(plain.lstrip("#"))
        plain = plain.lstrip("# ")
        cpl, lh = {1: ((width - 40) / 15, 52), 2: ((width - 40) / 12.5, 44),
                   3: ((width - 40) / 10, 38)}.get(lvl, ((width - 40) / 7.6, 27))
        h += lh * max(1, math.ceil(len(plain) / cpl))
    return int(h)


def auto_sides(a, b):
    """Pick the sides an arrow leaves box a and enters box b, from where b sits relative to a."""
    ax, ay, aw, ah = a
    bx, by, bw, bh = b
    gap_x = max(bx - (ax + aw), ax - (bx + bw))
    gap_y = max(by - (ay + ah), ay - (by + bh))
    if gap_y >= gap_x:
        return ("bottom", "top") if by > ay else ("top", "bottom")
    return ("right", "left") if bx > ax else ("left", "right")


class Canvas:
    def __init__(self, aspect=None):
        self.nodes, self.edges, self.pos, self.members = [], [], {}, {}
        self.aspect = aspect or {}

    # ---------------------------------------------------------------- nodes
    def text(self, nid, text, x, y, w, col=None, h=None):
        h = h or text_height(text, w, self.aspect)
        n = {"id": nid, "type": "text", "text": text, "x": int(x), "y": int(y), "width": int(w), "height": int(h)}
        if color(col):
            n["color"] = color(col)
        self.nodes.append(n)
        self.pos[nid] = (int(x), int(y), int(w), int(h))
        return int(h)

    def group(self, gid, label, ids, col=None, pad=40, top=56):
        xs = [self.pos[i][0] for i in ids]
        ys = [self.pos[i][1] for i in ids]
        xe = [self.pos[i][0] + self.pos[i][2] for i in ids]
        ye = [self.pos[i][1] + self.pos[i][3] for i in ids]
        g = {"id": gid, "type": "group", "label": label, "x": int(min(xs) - pad), "y": int(min(ys) - pad - top),
             "width": int(max(xe) - min(xs) + 2 * pad), "height": int(max(ye) - min(ys) + 2 * pad + top)}
        if color(col):
            g["color"] = color(col)
        self.nodes.insert(0, g)
        self.pos[gid] = (g["x"], g["y"], g["width"], g["height"])
        members = set()
        for i in ids:
            members.add(i)
            members |= self.members.get(i, set())
        self.members[gid] = members
        return gid

    def edge(self, a, b, label=None, col=None, arrow=True, sides=None):
        fs, ts = sides or auto_sides(self.pos[a], self.pos[b])
        e = {"id": f"e{len(self.edges) + 1}", "fromNode": a, "fromSide": fs, "toNode": b, "toSide": ts}
        if not arrow:
            e["toEnd"] = "none"
        if color(col):
            e["color"] = color(col)
        if label:
            e["label"] = label
        self.edges.append(e)

    # ---------------------------------------------------------------- geometry
    def bottom(self, *ids):
        return max(self.pos[i][1] + self.pos[i][3] for i in ids)

    def right(self, *ids):
        return max(self.pos[i][0] + self.pos[i][2] for i in ids)

    def bbox(self):
        p = self.pos.values()
        return (min(v[0] for v in p), min(v[1] for v in p),
                max(v[0] + v[2] for v in p), max(v[1] + v[3] for v in p))

    def top_ids(self):
        """Ids not inside any group of this canvas."""
        inner = set().union(*self.members.values()) if self.members else set()
        return [n["id"] for n in self.nodes if n["id"] not in inner]

    def paste(self, other, dx, dy):
        """Copy another canvas into this one, shifted by dx, dy."""
        for n in other.nodes:
            m = dict(n, x=n["x"] + int(dx), y=n["y"] + int(dy))
            self.nodes.append(m)
            self.pos[m["id"]] = (m["x"], m["y"], m["width"], m["height"])
        for e in other.edges:
            self.edges.append(dict(e, id=f"e{len(self.edges) + 1}"))
        self.members.update(other.members)

    # ---------------------------------------------------------------- checks and output
    def problems(self):
        ids = [n["id"] for n in self.nodes]
        dup = sorted({i for i in ids if ids.count(i) > 1})
        probs = [f"duplicate id {i}" for i in dup]
        probs += [f"arrow {e['id']} points to a missing card" for e in self.edges
                  if e["fromNode"] not in ids or e["toNode"] not in ids]
        cards = [n for n in self.nodes if n["type"] != "group"]
        groups = [n for n in self.nodes if n["type"] == "group"]

        def ov(a, b):
            return a["x"] < b["x"] + b["width"] and b["x"] < a["x"] + a["width"] and \
                a["y"] < b["y"] + b["height"] and b["y"] < a["y"] + a["height"]

        def inside(a, b):
            return a["x"] >= b["x"] and a["y"] >= b["y"] and a["x"] + a["width"] <= b["x"] + b["width"] and \
                a["y"] + a["height"] <= b["y"] + b["height"]
        probs += [f"cards overlap: {a['id']} / {b['id']}" for i, a in enumerate(cards) for b in cards[i + 1:]
                  if ov(a, b)]
        for g in groups:
            mem = self.members.get(g["id"], set())
            for n in cards:
                if ov(n, g) and n["id"] not in mem:
                    probs.append(f"card {n['id']} lies on frame {g['id']}")
                if n["id"] in mem and not inside(n, g):
                    probs.append(f"card {n['id']} sticks out of frame {g['id']}")
        probs += [f"frames cross: {a['id']} / {b['id']}" for i, a in enumerate(groups) for b in groups[i + 1:]
                  if ov(a, b) and not (inside(a, b) or inside(b, a))]
        return probs

    def save(self, path, keep_user_cards=True):
        """Write the .canvas. Cards and arrows the person added in Obsidian survive a rebuild."""
        for n in self.nodes:
            if n["type"] == "text" and not OBSIDIAN_ID.match(n["id"]):
                n["text"] = safe(n["text"])
        kept = 0
        if keep_user_cards and os.path.exists(path):
            old = json.load(open(path, encoding="utf-8"))
            mine = [n for n in old.get("nodes", []) if OBSIDIAN_ID.match(n["id"])]
            self.nodes += mine
            for n in mine:
                self.pos[n["id"]] = (n["x"], n["y"], n["width"], n["height"])
                self.members.setdefault(n["id"], set())
            have = {n["id"] for n in self.nodes}
            self.edges += [e for e in old.get("edges", []) if OBSIDIAN_ID.match(e["id"])
                           and e["fromNode"] in have and e["toNode"] in have]
            kept = len(mine)
        os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
        with open(path, "w", encoding="utf-8", newline="\n") as f:
            json.dump({"nodes": self.nodes, "edges": self.edges}, f, ensure_ascii=False, indent="\t")
        x0, y0, x1, y1 = self.bbox()
        cards = sum(1 for n in self.nodes if n["type"] != "group")
        return {"cards": cards, "arrows": len(self.edges), "size": f"{x1 - x0}x{y1 - y0}",
                "kept_user_cards": kept, "problems": self.problems()}
