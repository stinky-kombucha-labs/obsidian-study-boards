# Board spec

A board is one JSON file. `boardkit` turns it into an Obsidian `.canvas`: it sizes every card from its text,
places frames, routes arrows, escapes `$` for Obsidian and checks that nothing overlaps.

```text
board
├── title, legend            two cards at the top
├── parts[]                  stacked top to bottom, centered
│   ├── frames[]             a "stack" part: frames under each other
│   └── columns[]            a "columns" part: side by side, each with a header and its own frames
│       └── frames[]
│           └── blocks[]     inside a frame, top to bottom
│               ├── row      cards left to right
│               └── command  concept → command → line by line → pieces → result → what to change
└── edges[]                  arrows between any two cards, across frames and parts
```

## Card

```json
{"id": "sf_mft", "text": "### 📚 $MFT · the table of every file\nPath: `C:\\$MFT` ...", "color": "purple", "w": 470}
```

| field | meaning |
|---|---|
| `id` | unique on the whole board; arrows refer to it |
| `text` | markdown. Start with a `###` heading that states the fact itself |
| `color` | `red` `orange` `yellow` `green` `cyan` `purple` `pink` `gray`, an Obsidian number `"1"`–`"6"` or a hex value |
| `w` | width in px (default 560). Height is estimated from the text |
| `h` | fixed height, only if the estimate is off |

Write `$` as is. The builder escapes it, because Obsidian renders any `$…$` pair as LaTeX math.

A bullet list right under a line of text («**Pick it when:**») becomes `•` lines of that paragraph.
Obsidian leaves an empty gap between a paragraph and a list, so the line would float away from its items.
A list right under a heading stays a list.

## Images

A card shows a picture with a markdown embed that sets the width: `![alt|W](url)`. Make the card 40 px
wider than the picture, and put the fact the picture proves into the card's heading.

```json
{"title": "# 🧰 A tool board",
 "images": {"https://example.com/shot1.png": 0.49},
 "parts": [{"frames": [{"blocks": [{"row": [
   {"id": "s1", "w": 640,
    "text": "### 📂 The output folder has one subfolder per drive letter\n![|600](https://example.com/shot1.png)"}
 ]}]}]}]}
```

`images` maps each picture's URL to its height divided by its width (1566×770 → 0.49). The builder uses it to
size the card. A URL missing from the map counts as 0.5, so a tall screenshot overflows its card. Get the
ratio from the picture's natural size, for example from `naturalWidth` and `naturalHeight` in a browser.
For a picture stored in the vault (`![[shot.png|600]]`) the builder can't estimate the height, so set `h`.

## Frame

```json
{"id": "p1b", "label": "🗄️ What NTFS keeps on C: · your files and its hidden system files",
 "color": "purple", "anchor": "L2", "blocks": [ ... ], "edges": [ ... ]}
```

`label` is the frame's title, visible at any zoom level: make it say what the frame is about.
Without `label` the cards are placed without a frame. `anchor` (stack parts only) is the card that sits on
the board's center line. `edges` here may only connect cards of this frame.

### Row block

```json
{"row": [card, card, card], "gap": 80, "chain": ["label 1→2", "label 2→3"], "chain_color": "cyan",
 "x": 0, "under": "L3b", "dy": 40}
```

- cards go left to right, `gap` px apart; a card's own `dx` overrides the gap before it
- `chain`: `true` or a list of labels draws arrows between neighbours
- a card may carry `below`: cards stacked under it. `"link": "up"` draws an arrow from the lower card to the
  one above (a question pointing at what it asks about), `"link": "down"` the other way; `label`, `dy`
- `under`: start at the x of an earlier card; `x`: extra offset; `dy`: extra space above the block

### Command block

The layout for every command, script or query: read left to right.

```json
{"command": {
  "id": "cmd_ts",
  "title": "⏱️ Files changed inside the incident window",
  "code": "Get-ChildItem C:\\Users -Recurse -File -Force -EA 0 |\n  Where-Object { ... }",
  "lang": "powershell",
  "concepts": [card],
  "link": "check it",
  "lines": [
    {"code": "Get-ChildItem C:\\Users -Recurse -File -Force -EA 0 |",
     "pieces": [
       {"code": "Get-ChildItem <folder>", "text": "Lists what is inside a folder…",
        "edit": "Change C:\\Users to the folder you need, C:\\ for the whole disk."},
       {"code": "-EA 0", "text": "Short for -ErrorAction SilentlyContinue…"}]}],
  "result": "### ✅ Every file under C:\\Users changed inside your window\n…",
  "cases": [
    {"row": 0, "when": "nothing printed?", "kind": "change", "text": "### 🔧 Nothing printed → widen the dates…"},
    {"row": 0, "when": "still nothing?", "kind": "check", "text": "### 🔀 Still nothing → run as administrator\n`-EA 0` ({piece:-EA 0}) hides…"}]
}}
```

- `concepts`: what the command is for, in the first column. A red concept card (a question) gets a red arrow
- `lines`: one card per line of code, its `pieces` to the right of it, numbered ① ② ③ across the whole command
- a piece with `edit` turns pink and shows the edit in bold: the part you change for your own case
- `cases` sit to the right of the result. Cases with the same `row` form a chain («still nothing?» → next).
  `kind: change` is pink (an edit), `kind: check` is neutral (something to check). `{piece:-EA 0}` becomes
  «piece ⑤»

## Part

```json
{"label": "🧱 Part 1 · How NTFS is built", "frames": [ ... ]}
{"label": "🔎 Part 2 · Three kinds of evidence", "columns": [
  {"id": "g1", "label": "🏷️ Category 1 · File attributes", "color": "cyan",
   "header": card, "frames": [ ... ], "footer": [card]}]}
```

A column's header sits above its frame and is joined to it by a line. `footer` cards go under the frames.

## Edges

```json
{"from": "B1h", "to": "L6a", "label": "comes from 6a", "color": "cyan", "sides": ["top", "bottom"], "arrow": true}
```

Sides are picked from where the cards sit; set `sides` when an arrow would cut through a card.

## Your own cards survive a rebuild

Cards and arrows you add in Obsidian get 16-character hex ids. When the builder writes over an existing
`.canvas`, it keeps them (and arrows between them and the generated cards). Use `--fresh` to drop them.
