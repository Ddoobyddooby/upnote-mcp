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
_SPACES = re.compile(r"\s+")  # any whitespace run (incl. U+00A0 and line breaks) = one space


def _squash(text: str) -> str:
    """Drop markers first, then keep words apart: ``A B`` and ``AB`` must stay different."""
    return _SPACES.sub(" ", _DROPPED.sub("", text)).strip()


def _breaks_to_space(text: str) -> str:
    """UpNote stores a line that is only ``<br>`` as an empty line (measured 2026-12-08).

    Deliberately not a Markdown parser: with a backtick or ``~~~`` anywhere (code may be
    involved) nothing changes, and a ``<br>`` that is not a whole line stays text. Whatever
    this misses ends as ``unconfirmed`` (the safe side), never as a wrong ``created``.
    """
    if "`" in text or "~~~" in text:
        return text
    lines = ["" if _BREAK_LINE.fullmatch(ln) else ln for ln in text.splitlines()]
    return "\n".join(lines)


def body_key(text: str, markdown: bool) -> str:
    """Comparable form of a note body: what UpNote keeps when it converts ``text``.

    UpNote returns no id, so a new note is tied to a request by title and this key. It drops
    what the conversion may change (block markers of Markdown, inline markers, link targets)
    and treats any whitespace run as one space, so the words and their spacing stay. An
    unexpected conversion simply does not match, which ends in ``unconfirmed`` (the safe side).
    """
    if markdown:
        lines = []
        for line in _LINK.sub(r"\1", _breaks_to_space(text)).splitlines():
            if _TABLE_RULE.match(line):  # UpNote drops the header separator row
                continue
            while m := _BLOCK_MARK.match(line):
                line = line[m.end() :]
            lines.append(line)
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
