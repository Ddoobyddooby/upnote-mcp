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


_BLOCK_MARK = re.compile(r"^\s*(?:#+|>+|[-*+]|\d+[.)]|\[[ xX]\])(?:\s+|$)")
_LINK = re.compile(r"(?<!!)\[([^\]]*)\]\([^)]*\)")  # [text](url) keeps "text"; images are left
_TABLE_RULE = re.compile(r"^[\s|:\-]*\|[\s|:\-]*$")  # |---|:-:| (needs a pipe: "---" is not one)
_DROPPED = re.compile("[|​*_`~]")  # table pipes, zero-width space, inline markers
# <br> that is not escaped (a backslash before it); a one-line code span matches first, so a
# <br> inside it is returned unchanged
_BREAK = re.compile(r"(?P<code>(`+).+?\2)|(?<!\\)<br\s*/?>", re.IGNORECASE)
_SPACES = re.compile(r"\s+")  # any whitespace run (incl. U+00A0 and line breaks) = one space


def _squash(text: str) -> str:
    """Drop markers first, then keep words apart: ``A B`` and ``AB`` must stay different."""
    return _SPACES.sub(" ", _DROPPED.sub("", text)).strip()


def _breaks_to_space(text: str) -> str:
    """UpNote stores a real ``<br>`` as an empty line (measured 2026-12-08). Code spans,
    fenced and indented code blocks and an escaped ``\\<br>`` are left alone: how UpNote
    stores ``<br>`` there is unmeasured, so such a body may stay unconfirmed (the safe side)."""
    out: list[str] = []
    fence = ""
    for line in text.splitlines():
        bare = line.lstrip()
        if fence:
            out.append(line)
            fence = "" if bare.startswith(fence) else fence
        elif bare[:3] in ("```", "~~~") and len(line) - len(bare) < 4:
            fence = bare[:3]
            out.append(line)
        elif line.startswith(("    ", "\t")):  # indented code block
            out.append(line)
        else:
            out.append(_BREAK.sub(lambda m: m.group() if m.group("code") else " ", line))
    return "\n".join(out)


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


def open_url(url: str, platform: str | None = None) -> None:
    """Hand ``url`` to the OS handler for ``upnote://`` (the UpNote desktop app)."""
    plat = platform or sys.platform
    try:
        if plat == "win32":
            os.startfile(url)  # type: ignore[attr-defined]  # noqa: S606 - fixed upnote:// URL
        elif plat == "darwin":
            # -g: do not bring UpNote to the front
            subprocess.run(["open", "-g", url], check=True, timeout=10, capture_output=True)  # noqa: S603, S607
        else:
            raise OpenError("Creating notes is supported on Windows and macOS only.")
    except OpenError:
        raise
    except subprocess.TimeoutExpired:
        raise OpenError("UpNote did not answer in time.", uncertain=True) from None
    except (OSError, ValueError, subprocess.SubprocessError):
        raise OpenError("The UpNote app could not be opened. Is it installed?") from None
