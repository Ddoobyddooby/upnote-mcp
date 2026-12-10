"""Note creation through UpNote's official URL scheme (C-01). Never touches the database.

The UpNote app handles ``upnote://x-callback-url/note/new`` and writes the note itself; the
server only opens the URL with the OS handler and later confirms the result read-only.
"""

from __future__ import annotations

import os
import re
import subprocess
import sys
from urllib.parse import quote, urlencode

# Windows ShellExecute rejects URLs near 32,767 characters (C-01 POC: 32,046 worked).
MAX_URL_LEN = 32_000


class OpenError(Exception):
    """The URL could not be handed to the UpNote app. The message never holds the URL.

    ``uncertain``: the request may still have reached the app (e.g. a timeout), so the caller
    must not report a definite failure.
    """

    def __init__(self, message: str, *, uncertain: bool = False) -> None:
        super().__init__(message)
        self.uncertain = uncertain


def note_url(title: str, text: str, markdown: bool, notebook: str | None = None) -> str:
    """``notebook``: the top-down path ``Parent/Child`` (the app creates missing steps)."""
    params = {"title": title, "text": text}
    params["markdown"] = "true" if markdown else "false"
    if notebook is not None:
        params["notebook"] = notebook
    # safe="" (urlencode default): '/', '&', '#', '+', '?' and '=' are all percent-encoded.
    return "upnote://x-callback-url/note/new?" + urlencode(params, quote_via=quote)


def open_note_url(note_id: str) -> str:
    """URL that makes UpNote show the note with this id (``notes.id``)."""
    return "upnote://x-callback-url/openNote?noteId=" + quote(note_id, safe="")


def open_notebook_url(notebook_id: str) -> str:
    """URL that makes UpNote list the notes of the notebook with this id."""
    return "upnote://x-callback-url/openNotebook?notebookId=" + quote(notebook_id, safe="")


_BLOCK_MARK = re.compile(r"^\s*(?:#+|>+|[-*+]|\d+[.)]|\[[ xX]\])(?:\s+|$)")
_LINK = re.compile(r"(?<!!)\[([^\]]*)\]\([^)]*\)")  # [text](url) keeps "text"; images are left
_TABLE_RULE = re.compile(r"^[\s|:\-]*\|[\s|:\-]*$")  # |---|:-:| (needs a pipe: "---" is not one)
_DROPPED = re.compile("[|​*_`~]")  # table pipes, zero-width space, inline markers
_BREAK_LINE = re.compile(r"<br\s*/?>\s*", re.IGNORECASE)  # a whole line, no leading space
_RULE = re.compile(r"^ {0,3}(?:-[ \t]*){3,}$|^ {0,3}(?:\*[ \t]*){3,}$|^ {0,3}(?:_[ \t]*){3,}$")
_SETEXT = re.compile(r"^ {0,3}(?:=+|-+)[ \t]*$")  # heading underline under a text line
_SPACES = re.compile(r"\s+")  # any whitespace run (incl. U+00A0 and line breaks) = one space


def _squash(text: str) -> str:
    """Drop markers first, then keep words apart: ``A B`` and ``AB`` must stay different."""
    return _SPACES.sub(" ", _DROPPED.sub("", text)).strip()


_LINE_END = re.compile(r"\r\n|\r|\n")
# str.splitlines() also cuts at these; CommonMark does not treat them as a line end
_ODD_BREAKS = re.compile("[\x0b\x0c\x1c-\x1e\x85\u2028\u2029]")


def _split_lines(text: str) -> list[str]:
    """Lines as CommonMark sees them: ``\\r\\n``, ``\\r`` and ``\\n`` only."""
    lines = _LINE_END.split(text)
    if lines and not lines[-1]:
        lines.pop()  # a final line end opens no new line (as splitlines does)
    return lines


def _breaks_to_space(text: str) -> str:
    """UpNote stores a line that is only ``<br>`` as an empty line (measured 2026-12-08).

    Deliberately not a Markdown parser: with a backtick or ``~~~`` anywhere (code may be
    involved) nothing changes, and a ``<br>`` that is not a whole line stays text. Whatever
    this misses ends as ``unconfirmed`` (the safe side), never as a wrong ``created``.
    """
    if "`" in text or "~~~" in text:
        return text
    lines = ["" if _BREAK_LINE.fullmatch(ln) else ln for ln in _split_lines(text)]
    return "\n".join(lines)


_OPEN_FENCE = re.compile(r"^ {0,3}(`{3,}|~{3,})(.*)$")
_PUNCT = frozenset("!\"#$%&'()*+,-./:;<=>?@[\\]^_`{|}~")
_TICKS = re.compile(r"`+")
_MASK_OPEN, _MASK_CLOSE = "\ue000", "\ue001"


def _opens_fence(line: str) -> str:
    """The fence run when ``line`` opens a fenced code block, else "" (CommonMark 4.5: the info
    string of a backtick fence holds no backtick, so a one-line ```code``` is inline code)."""
    m = _OPEN_FENCE.match(line)
    if not m or (m.group(1)[0] == "`" and "`" in m.group(2)):
        return ""
    return m.group(1)


def _closes_fence(line: str, fence: str) -> bool:
    m = _OPEN_FENCE.match(line)
    return bool(
        m and m.group(1)[0] == fence[0] and len(m.group(1)) >= len(fence) and not m.group(2).strip()
    )


def _inline(line: str) -> str:
    """Link text and backslash escapes outside code spans; code spans are kept exactly.

    Anything it cannot place with certainty (a backtick run without its closer, which may be a
    code span that goes on in the next line) is returned untouched, so information is kept
    and the body ends as ``unconfirmed`` rather than as a wrong ``created``.
    """
    if _MASK_OPEN in line or _MASK_CLOSE in line:
        return line
    held: list[str] = []

    def hold(piece: str) -> str:
        held.append(piece)
        return f"{_MASK_OPEN}{len(held) - 1}{_MASK_CLOSE}"

    out: list[str] = []
    i, n = 0, len(line)
    while i < n:
        ch = line[i]
        if ch == "\\" and i + 1 < n and line[i + 1] in _PUNCT:
            out.append(hold(line[i + 1]))  # an escaped mark is plain text, never syntax
            i += 2
        elif ch == "`":
            run = _TICKS.match(line, i)
            if run is None:  # unreachable: line[i] is a backtick
                return line
            width = run.end() - i
            closer = next(
                (m for m in _TICKS.finditer(line, run.end()) if m.end() - m.start() == width), None
            )
            if closer is None:
                return line
            out.append(hold(line[i : closer.end()]))  # the code span, backslashes and all
            i = closer.end()
        else:
            out.append(ch)
            i += 1
    text = _LINK.sub(r"\1", "".join(out))
    return re.sub(f"{_MASK_OPEN}(\\d+){_MASK_CLOSE}", lambda m: held[int(m.group(1))], text)


def _unclosed(line: str) -> bool:
    """True when ``line`` opens a code span or a link text ``[`` it does not close itself."""
    i, n, depth = 0, len(line), 0
    while i < n:
        ch = line[i]
        if ch == "\\" and i + 1 < n and line[i + 1] in _PUNCT:
            i += 2
        elif ch == "`":
            run = _TICKS.match(line, i)
            if run is None:
                return True
            width = run.end() - i
            closer = next(
                (m for m in _TICKS.finditer(line, run.end()) if m.end() - m.start() == width), None
            )
            if closer is None:
                return True
            i = closer.end()
        else:
            depth += (ch == "[") - (ch == "]" and depth > 0)
            i += 1
    return depth > 0


def _indented(line: str) -> bool:
    """Does the line hold a tab or four spaces in a row, anywhere?

    Such a run may open an indented code block (also after a quote or list marker, or after
    a few spaces and a tab), where a backslash is literal. That is not told apart here.
    """
    return bool(line.strip()) and ("\t" in line or "    " in line)


def _crosses_lines(lines: list[str]) -> bool:
    """Outside fences: does an inline construct (code span, link text) run past its line?

    Block rules (rules, underlines, markers) cannot be judged line by line inside such a
    construct, so the caller then keeps the whole body as written. The same goes for a line
    outside a fence with a tab or four spaces in a row (see ``_indented``).
    """
    fence = ""
    for raw in lines:
        if fence:
            fence = "" if _closes_fence(raw, fence) else fence
        elif not (fence := _opens_fence(raw)) and (_indented(raw) or _unclosed(raw)):
            return True
    return False


def body_key(text: str, markdown: bool) -> str:
    """Comparable form of a note body: what UpNote keeps when it converts ``text``.

    UpNote returns no id, so a new note is tied to a request by title and this key. It drops
    what the conversion may change (block markers of Markdown, inline markers, link targets)
    and treats any whitespace run as one space, so the words and their spacing stay. An
    unexpected conversion simply does not match, which ends in ``unconfirmed`` (the safe side).

    Lines are handled in order: fenced code first (kept as it is), then block markers on the
    line as written (an escaped marker is no marker), then links and escapes outside code spans.
    """
    if markdown:
        lines: list[str] = []
        fence = ""  # the opening fence while inside a code block
        para = False  # the previous line is an open paragraph (a setext underline may follow)
        container = False  # in a list or quote until the next blank line (continuations unclear)
        if _ODD_BREAKS.search(text):
            return _squash(text)  # a line separator Markdown ignores: keep everything
        source = _split_lines(_breaks_to_space(text))
        if _crosses_lines(source):
            return _squash("\n".join(source))  # cannot judge line by line: keep everything
        for raw in source:
            if fence:
                if _closes_fence(raw, fence):
                    fence = ""  # closing fence: no text of its own
                else:
                    lines.append(raw)  # code is stored as it is: nothing is taken off
                continue
            if not raw.strip():
                para = container = False
                lines.append("")
                continue
            if fence := _opens_fence(raw):  # opening fence and its info word: no text of their own
                para = False
                continue
            if _RULE.match(raw) or (para and _SETEXT.match(raw)):
                para = False  # a rule or a heading underline leaves no text
                continue
            if _TABLE_RULE.match(raw):  # UpNote drops the header separator row
                para = False
                continue
            line, marked = raw, False
            while m := _BLOCK_MARK.match(line):
                line, marked = line[m.end() :], True
            container = container or marked
            para = not container and "|" not in raw and (len(raw) - len(raw.lstrip(" "))) < 4
            lines.append(_inline(line))
        text = "\n".join(lines)
    return _squash(text)


def stored_body_key(stored: str) -> str:
    """Key of a stored ``notes.text`` (title line, newline, converted body): body only."""
    return _squash(stored.partition("\n")[2])


def open_url(url: str, platform: str | None = None, *, foreground: bool = False) -> None:
    """Hand ``url`` to the OS handler for ``upnote://`` (the UpNote desktop app).

    macOS: ``open -g`` keeps the app in the background (creating notes); ``foreground=True``
    drops ``-g`` so the app comes to the front (opening a note). Windows ignores the flag.
    """
    plat = platform or sys.platform
    try:
        if plat == "win32":
            os.startfile(url)  # type: ignore[attr-defined]  # noqa: S606 - fixed upnote:// URL
        elif plat == "darwin":
            cmd = ["open", url] if foreground else ["open", "-g", url]
            subprocess.run(cmd, check=True, timeout=10, capture_output=True)  # noqa: S603, S607
        else:
            raise OpenError("Opening UpNote is supported on Windows and macOS only.")
    except OpenError:
        raise
    except subprocess.TimeoutExpired:
        raise OpenError("UpNote did not answer in time.", uncertain=True) from None
    except (OSError, ValueError, subprocess.SubprocessError):
        raise OpenError("The UpNote app could not be opened. Is it installed?") from None


def open_url_foreground(url: str) -> None:
    """``open_url`` that brings the app to the front (``open_note``)."""
    open_url(url, foreground=True)
