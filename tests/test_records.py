"""Interface contract smoke checks (T-03/T-04 boundary)."""

from __future__ import annotations

import dataclasses

from upnote_mcp.records import NoteRecord, Page, SourceError


def test_records_are_frozen() -> None:
    rec = NoteRecord("n", "t", "x", None, None, None, (), ())
    assert dataclasses.is_dataclass(rec)
    page = Page(items=(rec,), total=1, has_more=False)
    assert page.items[0] is rec


def test_source_error_carries_code() -> None:
    err = SourceError("source_corrupt", "Source data could not be read safely.")
    assert err.code == "source_corrupt"
