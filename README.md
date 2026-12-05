# Obsidian Study Boards

Turn a study note into **one big Obsidian Canvas board that you read instead of the note**.
A Claude Code skill writes the board from your note; a small Python builder lays it out.

![Part 1 of the example board: from the disk down to one file](docs/images/structure.png)

The example above is a board about NTFS artifacts for incident response (`examples/ntfs`).
It goes from the biggest entity to the smallest one, explaining each before anything else uses it:
disk → volume → NTFS system files → `$MFT` → one record → attributes and streams.

## What a board looks like

**Every topic is its own frame.** You can stop at one frame and understand it without reading the rest.
Frame labels say what the frame is about, so the zoomed-out board is a table of contents.

**Every command is read left to right.** What it is for → the command → each line of it → each piece of the
line, numbered → ✅ what you get.

![A command frame: concept, command, line by line, piece by piece, result, what to change](docs/images/command-frame.png)

**Pink marks what you change for your own case.** The pieces you edit are pink and say in bold what to put
there. After the result, pink cards cover the cases where the output isn't what you expect: nothing printed,
still nothing, too many results.

![What to change: nothing printed → widen the folder; still nothing → run as administrator](docs/images/what-to-change.png)

**Questions sit next to the element they ask about.** A red card quotes the question from the note and
answers it right there, with an arrow to the element. You can add your own red cards in Obsidian and ask
Claude to answer them; rebuilding the board keeps them.

![A question card answered next to the Mark of the Web cards](docs/images/questions-in-place.png)

The whole example board, 145 cards in three parts:

![The whole example board](docs/images/overview.png)

## How it works

```text
your note.md ──(Claude + skills/study-board-canvas)──▶ board.json ──(boardkit.build)──▶ Board.canvas
                                                                       └──(boardkit.preview)──▶ fit check, screenshots
```

- **The skill** (`skills/study-board-canvas/SKILL.md`) tells Claude how to read a note and plan the board: big → small,
  one frame per topic, fact headings, commands taken apart, what to change, questions in place.
- **The builder** (`boardkit`) takes a JSON spec and does the parts a model is bad at: card sizes from the
  text, frame placement, arrow sides, layout checks. It also escapes `$`, because Obsidian renders any `$…$`
  pair as LaTeX math, even inside inline code.
- **The preview** renders the `.canvas` to HTML in Obsidian's dark style and uses headless Chrome or Edge to
  list cards whose text doesn't fit and to take screenshots. The pictures in this README come from it.

No dependencies beyond Python 3.9+. The preview needs Chrome or Edge.

## Quick start

With Claude Code:

```bash
pip install git+https://github.com/stinky-kombucha-labs/obsidian-study-boards
git clone https://github.com/stinky-kombucha-labs/obsidian-study-boards
cp -r obsidian-study-boards/skills/study-board-canvas ~/.claude/skills/
```

Then ask Claude: *«make a study board from `Notes/NTFS.md`»*.

By hand:

```bash
python -m boardkit.build examples/ntfs/board.json "MyVault/_maps/NTFS artifacts.canvas"
python -m boardkit.preview "MyVault/_maps/NTFS artifacts.canvas" board.html --check
python -m boardkit.preview "MyVault/_maps/NTFS artifacts.canvas" board.html --png board.png --zoom 0.12
```

## The spec in one picture (shortened)

```json
{
  "title": "# 💽 NTFS artifacts · from big to small",
  "parts": [
    {"label": "🧱 Part 1 · How NTFS is built", "frames": [
      {"label": "🗄️ What NTFS keeps on C:", "blocks": [
        {"row": [{"id": "L3a", "text": "### 📁 Your files: each one has a record in $MFT"},
                 {"id": "L3b", "text": "### ⚙️ NTFS system files: hidden, names start with $", "color": "purple"}]}
      ]}
    ]},
    {"label": "🔎 Part 2 · Three kinds of evidence", "columns": [
      {"label": "🏷️ File attributes", "color": "cyan", "header": {"id": "B1h", "text": "## …"},
       "frames": [{"label": "⏱️ Timestamps", "blocks": [{"command": {"id": "cmd_ts", "lines": ["…"]}}]}]}
    ]}
  ],
  "edges": [{"from": "L3a", "to": "L4", "label": "every file has a record here"}]
}
```

Full reference: [docs/spec.md](docs/spec.md). Full example: [examples/ntfs/board.json](examples/ntfs/board.json).

## Repository

```text
boardkit/                   builder, canvas writer, $-escaping, HTML preview
skills/study-board-canvas/  the Claude Code skill
examples/ntfs/              example spec and the .canvas it builds
docs/                       spec reference and screenshots
```

## License

MIT
