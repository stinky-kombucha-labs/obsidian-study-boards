"""Make card text safe for Obsidian.

Obsidian renders any pair of `$` signs in a paragraph as LaTeX math, even when the
`$` signs sit inside `inline code`. `$MFT ... $_` turns into italic math soup.

- fenced code blocks stay as they are (Obsidian never reads math in them)
- inline code that contains `$` becomes <code>...</code> with HTML entities,
  so no `$` or markdown sign is left in it
- every other `$` gets a backslash: `\\$` shows a plain dollar sign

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


def safe(text):
    """Return card text that Obsidian shows as written."""
    lines, fenced = [], False
    for ln in text.split("\n"):
        if ln.startswith("```"):
            fenced = not fenced
            lines.append(ln)
        else:
            lines.append(ln if fenced else _line(ln))
    return "\n".join(lines)
