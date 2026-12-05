"""Make card text safe for Obsidian.

Obsidian renders any pair of `$` signs in a paragraph as LaTeX math, even when the
`$` signs sit inside `inline code`. `$MFT ... $_` turns into italic math soup.

- fenced code blocks stay as they are (Obsidian never reads math in them)
- inline code that contains `$` becomes <code>...</code> with HTML entities,
  so no `$` or markdown sign is left in it
- every other `$` gets a backslash: `\\$` shows a plain dollar sign

Obsidian also puts an empty gap between a paragraph and a list that follows it, so
«Pick it when:» ends up a line away from its own items.

- a flat bullet list right under a line of text becomes `•` lines of that paragraph

Running it twice changes nothing.
"""
import html
import re

_ENT = {"\\": "&#92;", "$": "&#36;", "_": "&#95;", "*": "&#42;", "[": "&#91;", "]": "&#93;",
        "|": "&#124;", "~": "&#126;", "=": "&#61;"}
_SPAN = re.compile(r"(`+)(.+?)\1")
_BARE = re.compile(r"(?<!\\)\$")


def _code(m):
    body = m.group(2)
    if "$" not in body:
        return m.group(0)
    if m.group(1) != "`":
        body = body.strip()
    body = html.escape(body, quote=False)
    return "<code>" + "".join(_ENT.get(ch, ch) for ch in body) + "</code>"


def _line(s):
    out, last = [], 0
    for m in _SPAN.finditer(s):
        out.append(_BARE.sub(r"\\$", s[last:m.start()]))
        out.append(_code(m))
        last = m.end()
    out.append(_BARE.sub(r"\\$", s[last:]))
    return "".join(out)


_ITEM = re.compile(r"[-*+] \S")
_NUMBERED = re.compile(r"\d+[.)] ")


def _is_text(ln):
    """A line of paragraph text: not blank, indented, a heading, a list item, a table, a quote or an image."""
    return bool(ln.strip()) and ln[0] not in " \t#|>!`•" and not _ITEM.match(ln) \
        and not _NUMBERED.match(ln)


def safe(text):
    """Return card text that Obsidian shows as written."""
    lines, out, fenced, i = text.split("\n"), [], False, 0
    while i < len(lines):
        ln = lines[i]
        if ln.startswith("```") or fenced:
            fenced ^= ln.startswith("```")
            out.append(ln)
            i += 1
            continue
        out.append(_line(ln))
        if _is_text(ln):
            j = i + 1
            while j < len(lines) and _ITEM.match(lines[j]):
                j += 1
            nested = j < len(lines) and lines[j][:1] in (" ", "\t") and lines[j].strip()
            if j > i + 1 and not nested:
                out += ["• " + _line(item[2:]) for item in lines[i + 1:j]]
                i = j
                continue
        i += 1
    return "\n".join(out)
