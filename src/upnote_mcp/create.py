"""Note creation through UpNote's official URL scheme (C-01). Never touches the database.

The UpNote app handles ``upnote://x-callback-url/note/new`` and writes the note itself; the
server only opens the URL with the OS handler and later confirms the result read-only.
"""

from __future__ import annotations

import os
import subprocess
import sys
from urllib.parse import quote, urlencode

# Windows ShellExecute rejects URLs near 32,767 characters (C-01 POC: 32,046 worked).
MAX_URL_LEN = 32_000


class OpenError(Exception):
    """The URL could not be handed to the UpNote app. The message never holds the URL."""


def note_url(title: str, text: str, notebook: str | None, markdown: bool) -> str:
    params = {"title": title, "text": text}
    if notebook is not None:
        params["notebook"] = notebook
    params["markdown"] = "true" if markdown else "false"
    # safe="" (urlencode default): '/', '&', '#', '+', '?' and '=' are all percent-encoded.
    return "upnote://x-callback-url/note/new?" + urlencode(params, quote_via=quote)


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
    except (OSError, ValueError, subprocess.SubprocessError):
        raise OpenError("The UpNote app could not be opened. Is it installed?") from None
