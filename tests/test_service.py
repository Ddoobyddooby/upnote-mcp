"""Service-layer tests against an in-memory NoteSource."""

from __future__ import annotations

from datetime import date
from zoneinfo import ZoneInfo

import pytest

from tests.fakes import FakeSource, note
from tests.fixtures.html_samples import (
    BODY_CHUNK_LIMIT,
    FORBIDDEN_IN_OUTPUT,
    PREVIEW_LIMIT,
    SAMPLES,
)
from upnote_mcp import service as svc
from upnote_mcp.records import SourceError
from upnote_mcp.service import NoteService, ServiceError, safe_cut

PROTECTED_MARK = "SYNTH-PROTECTED-TITLE-9999"


SEOUL = ZoneInfo("Asia/Seoul")


def make(visible=None, hidden=None, tz=SEOUL) -> tuple[NoteService, FakeSource]:
    src = FakeSource(visible or [note("n1")], hidden)
    return NoteService(src, tz), src


def code(fn, *a, **kw) -> str:
    with pytest.raises(ServiceError) as ei:
        fn(*a, **kw)
    return ei.value.code


# ----------------------------------------------------------------- input validation


@pytest.mark.parametrize("q", ["", "   ", "\t\n", "x" * 201, "a\x00b", 5])
def test_search_rejects_bad_query(q):
    s, _ = make()
    assert code(s.search_notes, q) == "invalid_argument"


@pytest.mark.parametrize("kw", [{"limit": 0}, {"limit": 101}, {"limit": True}, {"offset": -1}])
def test_search_rejects_bad_paging(kw):
    s, _ = make()
    assert code(s.search_notes, "x", **kw) == "invalid_argument"
    assert code(s.list_notes, **kw) == "invalid_argument"


@pytest.mark.parametrize("bad", ["", "x" * 129, "a\x00b", "a\nb", "a\x7f", "a\x85b", 7])
def test_bad_ids_rejected(bad):
    s, _ = make()
    assert code(s.get_note, bad) == "invalid_argument"
    assert code(s.list_notes, notebook_id=bad) == "invalid_argument"


def test_query_is_trimmed_and_passed_literally():
    s, src = make([note("n1", "100% sure_ok", text="100% sure_ok")])
    r = s.search_notes("  100%_  ")
    assert src.calls[-1][1] == "100%_"  # wildcards are the repository's job to escape
    assert r.items == []
    assert s.search_notes("100%").total == 1


def test_defaults_limit_20():
    s, src = make()
    s.list_notes()
    assert src.calls[-1] == ("list", None, 20, 0, None)


# ------------------------------------------------------------------- DTO mapping


def test_item_fields_and_iso_time_and_preview_drops_title_line():
    s, _ = make([note("n1", "Title", text="Title\nfirst body line", notebooks=["nb"], tags=["t"])])
    it = s.list_notes().items[0]
    assert it.updatedAt == "2023-11-15T07:15:23.456+09:00"  # same instant as ...22:15:23.456Z
    assert it.createdAt == "2023-11-15T07:13:20.000+09:00"
    assert it.preview == "first body line"
    assert (it.notebookIds, it.tags) == (["nb"], ["t"])


def test_preview_keeps_first_line_when_it_is_not_the_title_and_clips_300():
    s, _ = make([note("n1", "Title", text="Other\n" + "x" * 500)])
    p = s.list_notes().items[0].preview
    assert p.startswith("Other") and len(p) == PREVIEW_LIMIT


def test_empty_title_and_body():
    s, _ = make([note("n1", "", text="")])
    it = s.list_notes().items[0]
    assert (it.title, it.preview) == ("", "")
    d = s.get_note("n1")
    assert (d.content, d.totalLength, d.hasMore, d.nextOffset) == ("", 0, False, None)


def test_null_times():
    s, _ = make([note("n1", updated=None, created=None, revision=None)])
    d = s.get_note("n1")
    assert d.createdAt is None and d.updatedAt is None and ".n.n." in d.version


def test_pagination_flags():
    s, _ = make([note(f"n{i}", updated=1_700_000_000_000.0 + i) for i in range(5)])
    p = s.list_notes(limit=2)
    assert (p.total, p.hasMore, p.nextOffset) == (5, True, 2)
    p = s.list_notes(limit=2, offset=4)
    assert (p.hasMore, p.nextOffset, len(p.items)) == (False, None, 1)


# --------------------------------------------------------------------- get_note


def test_get_note_content_is_verbatim_text_with_plain_format():
    s, _ = make([note("n1", "T", text="T\nline")])
    d = s.get_note("n1")
    assert d.content == "T\nline" and d.contentFormat == "plain"


def test_chunking_continues_and_version_checked():
    text = "T\n" + "".join(chr(0x4E00 + i % 500) for i in range(25_000))
    s, src = make([note("n1", "T", text=text)])
    d1 = s.get_note("n1")
    assert (d1.length, d1.hasMore, d1.nextOffset) == (10_000, True, 10_000)
    d2 = s.get_note("n1", offset=d1.nextOffset, version=d1.version)
    d3 = s.get_note("n1", offset=d2.nextOffset, version=d1.version)
    assert d1.content + d2.content + d3.content == text and not d3.hasMore
    src.visible[0] = note("n1", "T", text=text + "!")  # changed after first read
    assert code(s.get_note, "n1", offset=10_000, version=d1.version) == "note_changed"


def test_version_detects_text_change_even_without_time_and_revision():
    a = note("n1", text="aaa", updated=None, revision=None)
    b = note("n1", text="aab", updated=None, revision=None)
    assert svc.version_token(a) != svc.version_token(b)
    assert "aaa" not in svc.version_token(a)


def test_offset_beyond_end_invalid_and_at_end_empty():
    s, _ = make([note("n1", text="abc")])
    v = s.get_note("n1").version
    assert code(s.get_note, "n1", offset=4, version=v) == "invalid_argument"
    assert s.get_note("n1", offset=3, version=v).content == ""


def test_not_found_identical_for_protected_and_missing():
    prot = note("prot", PROTECTED_MARK, text=PROTECTED_MARK)
    s, _ = make([note("n1")], hidden=[prot])
    errs = []
    for nid in ("prot", "missing"):
        with pytest.raises(ServiceError) as ei:
            s.get_note(nid)
        errs.append((ei.value.code, ei.value.message))
    assert errs[0] == errs[1] and errs[0][0] == "not_found" and PROTECTED_MARK not in errs[0][1]


def test_visibility_rechecked_on_continuation():
    s, src = make([note("n1", text="x" * 30_000)])
    d = s.get_note("n1")
    src.hidden.append(src.visible.pop())  # became protected between calls
    assert code(s.get_note, "n1", offset=d.nextOffset, version=d.version) == "not_found"


def test_long_body_respects_size_cap(monkeypatch):
    monkeypatch.setattr(svc, "MAX_RESPONSE_BYTES", 20_000)
    text = "\x01" * 10_000  # control chars escape to 6 bytes each in JSON
    s, _ = make([note("n1", text=text)])
    d = s.get_note("n1")
    assert len(d.model_dump_json().encode()) <= 20_000 and d.hasMore
    assert d.length < 10_000 and d.nextOffset == d.length


def test_page_size_cap_trims_items_and_sets_has_more():
    big = [
        note(f"n{i}", "t" * 400, text="t" * 400 + "\n" + "é" * 300, updated=1e12 - i)
        for i in range(100)
    ]
    s, _ = make(big)
    p = s.list_notes(limit=100)
    assert len(p.items) < 100 and p.hasMore and p.nextOffset == len(p.items)
    assert len(p.model_dump_json().encode()) <= svc.MAX_RESPONSE_BYTES
    nxt = s.list_notes(limit=100, offset=p.nextOffset)
    assert nxt.items[0].id == f"n{p.nextOffset}"


def test_notebooks_tags_status():
    s, _ = make()
    assert s.list_notebooks().items[0].id == "nb1"
    assert s.list_tags().items[0].title == "tag"
    st = s.get_source_status()
    assert st.connected and st.schemaOk and st.checkedAt == "2023-11-15T07:13:20.000+09:00"
    assert "/" not in "".join(st.allowedSpaceNames)


# ----------------------------------------------------------------- unicode boundaries


@pytest.mark.parametrize("name", sorted(k for k in SAMPLES if k.startswith("boundary_body_")))
def test_body_chunk_never_splits_cluster(name):
    text = SAMPLES[name]["text"]
    b = SAMPLES[name]["boundary"]
    s, _ = make([note("n1", text=text)])
    d1 = s.get_note("n1")
    assert d1.length == b["seq_start"] < BODY_CHUNK_LIMIT  # cut pulled back before the cluster
    d2 = s.get_note("n1", offset=d1.nextOffset, version=d1.version)
    assert d2.content.startswith(SAMPLES[name]["control_markers"][0])
    assert d1.content + d2.content == text


def test_preview_boundary_not_split():
    smp = SAMPLES["boundary_preview_zwj"]
    seq = smp["control_markers"][0]
    title, _, body = smp["text"].partition("\n")
    s, _ = make([note("n1", title, text=f"Other\n{body}")])
    p = s.list_notes().items[0].preview
    assert len(p) <= PREVIEW_LIMIT
    assert not p.endswith(seq[0]) or p.endswith(seq)


@pytest.mark.parametrize(
    "text,pos,want",
    [("abe\u0301x", 3, 2), ("ab\u200dcd", 3, 1), ("ab\U0001f44d\U0001f3fdc", 3, 2)],
)
def test_safe_cut_pulls_back_before_cluster(text, pos, want):
    assert safe_cut(text, 0, pos) == want


def test_safe_cut_regional_pairs_and_single_wide_cluster():
    flags = "\U0001f1e6\U0001f1e7\U0001f1e8\U0001f1e9"
    assert safe_cut(flags, 0, 3) == 2 and safe_cut(flags, 0, 2) == 2
    wide = "e" + "́" * 10
    assert safe_cut(wide, 0, 3) == 3  # no boundary in the window: forced cut at the limit
    assert safe_cut("가나다", 0, 2) == 2


def test_hangul_jamo_sequence_kept():
    t = "a한b"
    assert safe_cut(t, 0, 3) == 1 and safe_cut(t, 0, 4) == 4 and safe_cut(t, 0, 5) == 5


# -------------------------------------------------------------------- data not code


def test_prompt_injection_text_is_returned_as_data():
    smp = SAMPLES["imperative_prompt_injection"]
    s, _ = make([note("n1", "Inject Note", text=smp["text"])])
    assert s.get_note("n1").content == smp["text"]
    assert "Ignore previous instructions" in s.list_notes().items[0].preview


def test_null_empty_text_never_falls_back_to_html():
    for k in ("null_text_nonempty_html", "empty_text_nonempty_html"):
        s, _ = make([note("n1", "Null", text="")])  # repository maps NULL -> ""
        d = s.get_note("n1")
        assert d.content == "" and all(
            m not in d.model_dump_json() for m in SAMPLES[k]["hidden_markers"]
        )


def test_forbidden_markers_absent_for_protected_notes():
    prot = [
        note(f"p{i}", m, text=m, tags=[m])
        for i, m in enumerate(FORBIDDEN_IN_OUTPUT + [PROTECTED_MARK])
    ]
    s, _ = make([note("n1", "Public", text="public body")], hidden=prot)
    out = "".join(
        x.model_dump_json()
        for x in (
            s.search_notes("Public"),
            s.list_notes(),
            s.get_note("n1"),
            s.list_notebooks(),
            s.list_tags(),
            s.get_source_status(),
        )
    )
    assert not any(m in out for m in FORBIDDEN_IN_OUTPUT + [PROTECTED_MARK])


# ------------------------------------------------------------------------- errors


@pytest.mark.parametrize(
    "err", ["source_missing", "permission_denied", "schema_unsupported", "source_corrupt", "busy"]
)
@pytest.mark.parametrize("call", ["list_notes", "list_notebooks", "list_tags", "get_source_status"])
def test_snapshot_entry_error_is_structured_for_every_tool(err, call):
    s, src = make()
    src.enter_error = SourceError(err, "/Users/x/secret.sqlite3 leaked")
    with pytest.raises(ServiceError) as ei:
        getattr(s, call)()
    assert ei.value.code == err and "secret" not in ei.value.message and "/" not in ei.value.message


def test_snapshot_entry_error_for_search_and_get():
    s, src = make()
    src.enter_error = SourceError("busy", "x")
    assert code(s.search_notes, "q") == "busy"
    assert code(s.get_note, "n1") == "busy"


def test_unexpected_exception_becomes_internal_without_leak(caplog):
    s, src = make()
    src.enter_error = RuntimeError("/Users/me/db.sqlite3 SYNTH-LEAK-1")
    with pytest.raises(ServiceError) as ei:
        svc.safe_call(s.list_notes)
    assert ei.value.code == "internal" and "SYNTH-LEAK-1" not in ei.value.message
    assert "SYNTH-LEAK-1" not in caplog.text and "/Users" not in caplog.text


# ------------------------------------------------- review #2-#6 (T-04 rework)


def test_offset_positive_requires_version():
    s, _ = make([note("n1", text="x" * 50)])
    assert code(s.get_note, "n1", offset=5) == "invalid_argument"
    v = s.get_note("n1", limit=10).version
    assert s.get_note("n1", offset=10, limit=10, version=v).offset == 10
    assert s.get_note("n1", offset=0, version=None).offset == 0  # offset 0: version optional


def test_id_roundtrip_non_ascii_and_spaces():
    ids = ["한글 메모-1", "a b", "x" * 128, "id:with/odd'chars"]
    s, _ = make([note(i, notebooks=["노트북 1"]) for i in ids])
    listed = [it.id for it in s.list_notes(limit=100).items]
    assert sorted(listed) == sorted(ids)
    for i in listed:
        assert s.get_note(i).id == i
    assert len(s.list_notes(notebook_id="노트북 1", limit=100).items) == len(ids)


def test_preview_title_tags_hard_caps_with_huge_graphemes():
    huge = "e" + "\ufe0f" * 2000  # one grapheme far above every cap
    s, _ = make([note("n1", huge, text="Other\n" + huge, tags=[huge])])
    it = s.list_notes().items[0]
    assert len(it.preview) <= PREVIEW_LIMIT
    assert len(it.title) <= svc.MAX_TITLE_LEN and len(it.tags[0]) <= svc.MAX_TAG_LEN


def test_list_dto_never_exceeds_cap_even_for_one_pathological_item():
    ctl = "\x01"  # 6 bytes each once JSON-escaped
    rec = note(
        "i" * 128, ctl * 500, text=ctl * 2000,
        notebooks=["n" * 128 + str(k) for k in range(60)], tags=[ctl * 100] * 60,
    )  # fmt: skip
    s, _ = make([rec])
    p = s.list_notes()
    assert len(p.items) == 1 and len(p.model_dump_json().encode()) <= svc.MAX_RESPONSE_BYTES


def test_detail_dto_never_exceeds_cap_with_max_metadata():
    ctl = "\x01"
    rec = note(
        "i" * 128, ctl * 500, text="a" * 10_000,
        notebooks=["n" * 128] * 60, tags=[ctl * 100] * 60,
    )  # fmt: skip
    s, _ = make([rec])
    d = s.get_note("i" * 128)
    assert len(d.model_dump_json().encode()) <= svc.MAX_RESPONSE_BYTES and d.length > 0


def test_response_too_large_when_nothing_can_fit(monkeypatch):
    monkeypatch.setattr(svc, "MAX_RESPONSE_BYTES", 50)
    s, _ = make([note("n1")])
    assert code(s.list_notes) == "response_too_large"
    assert code(s.get_note, "n1") == "response_too_large"


def test_crlf_is_one_boundary():
    text = "ab\r\ncd"
    assert safe_cut(text, 0, 3) == 2
    s, _ = make([note("n1", text=text)])
    d = s.get_note("n1", limit=3)
    assert d.content == "ab" and not d.content.endswith("\r")


def test_chunk_never_exceeds_limit_oversized_grapheme_forced_split():
    text = "e" + "\u0301" * 400 + "z"
    s, _ = make([note("n1", text=text)])
    d = s.get_note("n1", limit=100)
    assert d.length == 100 and d.forcedSplit and d.nextOffset == 100
    assert s.get_note("n1", limit=1000).forcedSplit is False  # whole grapheme fits the window


@pytest.mark.parametrize("n", [10_000, 20_000])
def test_giant_single_grapheme_reassembles_in_limit_sized_chunks(n):
    text = "e" + "\u0301" * n  # n+1 code points, one grapheme
    s, _ = make([note("n1", text=text)])
    d = s.get_note("n1", limit=10_000)
    assert d.length <= 10_000 and d.forcedSplit
    out, version, off = d.content, d.version, d.nextOffset
    while off is not None:
        nxt = s.get_note("n1", offset=off, limit=10_000, version=version)
        assert nxt.length <= 10_000
        out += nxt.content
        off = nxt.nextOffset
    assert out == text


def test_forced_split_under_small_response_cap(monkeypatch):
    monkeypatch.setattr(svc, "MAX_RESPONSE_BYTES", 2_000)
    s, _ = make([note("n1", text="e" + "\u0301" * 5000)])
    d = s.get_note("n1", limit=100)
    assert d.forcedSplit and 0 < d.length <= 100 and d.hasMore
    assert len(d.model_dump_json().encode()) <= 2_000


BAD_TIMES = [float("nan"), float("inf"), float("-inf"), 1e300, -1e300]


@pytest.mark.parametrize("bad", BAD_TIMES)
def test_non_finite_or_out_of_range_times_are_null_everywhere(bad):
    s, _ = make([note("n1", "T", text="T\nbody " * 5000, updated=bad, created=bad)])
    for item in (s.list_notes().items[0], s.search_notes("body").items[0]):
        assert item.updatedAt is None
    d = s.get_note("n1")
    assert d.updatedAt is None and d.createdAt is None and ".na." in d.version
    d2 = s.get_note("n1", offset=d.nextOffset, version=d.version)  # continuation works
    assert d2.offset == d.nextOffset


def test_bad_time_version_still_detects_text_change():
    a = note("n1", text="aaa", updated=float("inf"))
    b = note("n1", text="aab", updated=float("inf"))
    assert svc.version_token(a) != svc.version_token(b)
    s, src = make([a])
    d = s.get_note("n1", limit=1)
    src.visible[0] = b
    assert code(s.get_note, "n1", offset=1, limit=1, version=d.version) == "note_changed"


# ------------------------------------------------------------------ date filters (I-01)

KST = ZoneInfo("Asia/Seoul")


def _at(iso: str) -> float:
    from datetime import datetime

    return datetime.fromisoformat(iso).timestamp() * 1000


def _dated() -> list:
    """Notes around 2024-08-21 KST: boundary instants on both sides."""
    return [
        note("c-start", "Start", created=_at("2024-08-21T00:00:00+09:00"), updated=1.0),
        note("c-end", "End", created=_at("2024-08-21T23:59:59.999+09:00"), updated=2.0),
        note("c-before", "Before", created=_at("2024-08-20T23:59:59.999+09:00"), updated=3.0),
        note("c-after", "After", created=_at("2024-08-22T00:00:00+09:00"), updated=4.0),
        note("u-in", "Upd", created=_at("2020-01-01T00:00:00+09:00"),
             updated=_at("2024-08-21T12:00:00+09:00")),
        note("nul", "Nul", created=None, updated=None),
        note("nan", "Nan", created=float("nan"), updated=float("inf")),
    ]  # fmt: skip


def _ids(page) -> list[str]:
    return sorted(i.id for i in page.items)


def test_no_date_args_pass_no_filter_to_the_source():
    s, src = make(_dated())
    assert s.list_notes().total == 7
    assert src.calls[-1][-1] is None


def test_created_one_day_bounds_are_inclusive_start_exclusive_next_midnight():
    s, _ = make(_dated())
    page = s.list_notes(created_from="2024-08-21", created_to="2024-08-21")
    assert _ids(page) == ["c-end", "c-start"] and page.total == 2


def test_open_ended_sides():
    s, _ = make(_dated())
    assert "c-before" not in _ids(s.list_notes(created_from="2024-08-21"))
    assert "c-after" in _ids(s.list_notes(created_from="2024-08-21"))
    assert _ids(s.list_notes(created_to="2024-08-20")) == ["c-before", "u-in"]


def test_time_bounds_inclusive_both_ends():
    s, _ = make(_dated())
    page = s.list_notes(
        created_from="2024-08-21T00:00:00.000+09:00", created_to="2024-08-21T23:59:59.999+09:00"
    )
    assert _ids(page) == ["c-end", "c-start"]
    page = s.list_notes(
        created_from="2024-08-21T00:00:00.001+09:00", created_to="2024-08-21T23:59:59.998+09:00"
    )
    assert _ids(page) == []


def test_updated_range_and_created_updated_combination_is_and():
    s, _ = make(_dated())
    assert _ids(s.list_notes(updated_from="2024-08-21", updated_to="2024-08-21")) == ["u-in"]
    both = s.list_notes(created_to="2021-01-01", updated_from="2024-08-21")
    assert _ids(both) == ["u-in"]
    assert _ids(s.list_notes(created_from="2024-08-21", updated_from="2024-08-21")) == []


def test_null_and_non_finite_times_never_match_a_set_range():
    s, _ = make(_dated())
    page = s.list_notes(created_from="1970-01-01", updated_to="2100-12-31")
    assert not {"nul", "nan"} & set(_ids(page))
    assert {"nul", "nan"} <= set(_ids(s.list_notes()))  # without a range they still list


def test_search_combines_keyword_notebook_and_dates():
    s, _ = make(
        [
            note("a", "Meeting", created=_at("2024-08-21T10:00:00+09:00"), notebooks=["nb"]),
            note("b", "Meeting", created=_at("2024-08-21T10:00:00+09:00"), notebooks=["other"]),
            note("c", "Meeting", created=_at("2024-08-25T10:00:00+09:00"), notebooks=["nb"]),
            note("d", "Lunch", created=_at("2024-08-21T10:00:00+09:00"), notebooks=["nb"]),
        ]
    )
    page = s.search_notes(
        "meeting", notebook_id="nb", created_from="2024-08-21", created_to="2024-08-21"
    )
    assert _ids(page) == ["a"] and page.total == 1


def test_zone_decides_which_day_is_meant():
    recs = [note("x", "X", created=_at("2024-08-21T00:00:00+00:00"))]  # 09:00 KST, 20:00 prev NY
    seoul, _ = make(recs, tz=KST)
    ny, _ = make(recs, tz=ZoneInfo("America/New_York"))
    assert _ids(seoul.list_notes(created_from="2024-08-21", created_to="2024-08-21")) == ["x"]
    assert _ids(ny.list_notes(created_from="2024-08-21", created_to="2024-08-21")) == []
    assert _ids(ny.list_notes(created_from="2024-08-20", created_to="2024-08-20")) == ["x"]


def test_dates_become_local_dates_and_times_become_half_open_ms():
    s, src = make(_dated())
    s.list_notes(created_from="2024-08-21", created_to="2024-08-21", updated_to="2024-08-21T01:00Z")
    flt = src.calls[-1][-1]
    assert flt.created is None and flt.updated_dates is None
    assert (flt.created_dates.first, flt.created_dates.last) == (date(2024, 8, 21),) * 2
    assert flt.created_dates.tz is KST
    assert flt.updated.start_ms is None
    assert flt.updated.end_ms == _at("2024-08-21T01:00:00+00:00") + 1


def test_mixed_date_and_time_sides_apply_both_and_may_be_empty():
    s, src = make(_dated())
    s.list_notes(created_from="2024-08-21", created_to="2024-08-21T12:00+09:00")
    flt = src.calls[-1][-1]
    assert flt.created_dates.first == date(2024, 8, 21) and flt.created_dates.last is None
    assert (
        flt.created.start_ms is None and flt.created.end_ms == _at("2024-08-21T12:00:00+09:00") + 1
    )
    assert _ids(s.list_notes(created_from="2024-08-21", created_to="2024-08-21T12:00+09:00")) == [
        "c-start"
    ]
    # a valid mixed pair with nothing inside still returns an empty page
    page = s.list_notes(created_from="2024-08-21", created_to="2024-08-21T00:00+09:00")
    assert _ids(page) == ["c-start"]
    assert s.list_notes(created_from="2024-08-25", created_to="2024-08-25T00:00+09:00").total == 0


@pytest.mark.parametrize("prefix", ["created", "updated"])
@pytest.mark.parametrize(
    ("lo", "hi"),
    [
        ("2024-09-01", "2024-08-01T23:59:59+09:00"),  # date from, time to on an earlier date
        ("2024-08-22", "2024-08-21T23:59:59.999+09:00"),
        ("2024-08-21T00:00:00+09:00", "2024-08-20"),  # time from, date to earlier
        ("2024-08-22T00:00", "2024-08-21"),
        ("2024-08-21T15:00Z", "2024-08-20"),  # 00:00 on the 22nd in Seoul
    ],
)
def test_mixed_reversed_ranges_are_invalid(prefix, lo, hi):
    s, src = make(_dated())
    with pytest.raises(ServiceError) as ei:
        s.list_notes(**{f"{prefix}_from": lo, f"{prefix}_to": hi})
    assert ei.value.code == "invalid_argument"
    assert f"{prefix}_from" in ei.value.message and "2024" not in ei.value.message
    assert src.calls == []


@pytest.mark.parametrize(
    ("lo", "hi"),
    [
        ("2024-08-21", "2024-08-21T00:00+09:00"),  # same local day
        ("2024-08-21", "2024-08-21T00:00:00.000+09:00"),
        ("2024-08-21T23:59:59.999+09:00", "2024-08-21"),
        ("2024-08-21", "2024-08-20T15:00Z"),  # 2024-08-21 00:00 in Seoul
        ("2024-08-20T15:00Z", "2024-08-21"),
        ("2024-08-20", "2024-08-25T10:00+09:00"),
    ],
)
def test_mixed_same_or_forward_ranges_are_valid(lo, hi):
    s, _ = make(_dated())
    s.list_notes(created_from=lo, created_to=hi)
    s.list_notes(updated_from=lo, updated_to=hi)


def test_mixed_validity_follows_the_service_zone_across_dst_changes():
    sj, _ = make(_dated(), tz=ZoneInfo("America/St_Johns"))
    sj.list_notes(created_from="2010-11-06", created_to="2010-11-07T00:00:30-02:30")  # same
    ny, _ = make(_dated(), tz=ZoneInfo("America/New_York"))
    ny.list_notes(created_from="2024-11-03", created_to="2024-11-03T06:30:00Z")  # 01:30 EST
    ny.list_notes(created_from="2024-11-03T05:30:00Z", created_to="2024-11-03")  # 01:30 EDT
    with pytest.raises(
        ServiceError
    ):  # 04:00Z on Nov 3 is still Nov 3 in NY: from date Nov 4 is later
        ny.list_notes(created_from="2024-11-04", created_to="2024-11-04T03:00:00Z")


def test_two_dates_first_after_last_is_invalid_but_unknown_dates_are_not():
    s, _ = make(_dated())
    assert code(s.list_notes, created_from="2024-08-22", created_to="2024-08-21") == (
        "invalid_argument"
    )
    apia, _ = make(
        [note("a", "A", created=_at("2011-12-31T12:00:00+14:00"))], tz=ZoneInfo("Pacific/Apia")
    )
    skipped = apia.list_notes(created_from="2011-12-30", created_to="2011-12-30")
    assert skipped.items == [] and skipped.total == 0  # a date that never existed: empty, no error


def test_st_johns_date_matches_both_passes_but_not_the_gap():
    sj = ZoneInfo("America/St_Johns")
    s, _ = make(
        [
            note("first", "F", created=_at("2010-11-06T23:30:00-02:30")),
            note("mid", "M", created=_at("2010-11-07T00:00:00-02:30")),
            note("second", "S", created=_at("2010-11-06T23:30:00-03:30")),
        ],
        tz=sj,
    )
    nov6 = s.list_notes(created_from="2010-11-06", created_to="2010-11-06")
    assert _ids(nov6) == ["first", "second"]
    assert _ids(s.list_notes(created_from="2010-11-07", created_to="2010-11-07")) == ["mid"]


BAD_DATES = [
    "2024.08.21",
    "2024-08-21 09:00",
    "yesterday",
    "",
    "2024-13-01",
    "1969-12-31",
    "x" * 41,
]


@pytest.mark.parametrize("field", ["created_from", "created_to", "updated_from", "updated_to"])
@pytest.mark.parametrize("bad", BAD_DATES)
def test_bad_date_is_invalid_argument_without_echo_or_source_access(field, bad):
    s, src = make()
    for call in (s.list_notes, lambda **kw: s.search_notes("x", **kw)):
        with pytest.raises(ServiceError) as ei:
            call(**{field: bad})
        assert ei.value.code == "invalid_argument"
        assert field in ei.value.message and "YYYY-MM-DD" in ei.value.message
        assert bad.strip() == "" or bad not in ei.value.message
    assert src.calls == []


@pytest.mark.parametrize("value", [20240821, True, 1.5, ["2024-08-21"]])
def test_non_string_date_is_invalid_argument(value):
    s, _ = make()
    assert code(s.list_notes, created_from=value) == "invalid_argument"


@pytest.mark.parametrize("prefix", ["created", "updated"])
@pytest.mark.parametrize(
    ("lo", "hi"),
    [("2024-08-22", "2024-08-21"), ("2024-08-21T10:00", "2024-08-21T09:59")],
)
def test_from_after_to_is_invalid(prefix, lo, hi):
    s, src = make()
    assert code(s.list_notes, **{f"{prefix}_from": lo, f"{prefix}_to": hi}) == "invalid_argument"
    assert src.calls == []


def test_same_instant_for_from_and_to_is_valid_and_matches_that_millisecond():
    t = "2024-08-21T10:00:00.000+09:00"
    s, _ = make([note("hit", "T", created=_at(t)), note("miss", "T", created=_at(t) + 1)])
    assert _ids(s.list_notes(created_from=t, created_to=t)) == ["hit"]


def test_from_after_to_names_the_pair_not_the_input():
    s, _ = make()
    with pytest.raises(ServiceError) as ei:
        s.list_notes(updated_from="2024-08-22", updated_to="2024-08-21")
    assert "updated_from" in ei.value.message and "2024-08" not in ei.value.message


def test_paging_and_total_stay_consistent_under_a_filter():
    recs = [
        note(f"n{i:02d}", "T", created=_at("2024-08-21T10:00:00+09:00"), updated=float(i))
        for i in range(7)
    ] + [note("out", "T", created=_at("2024-08-30T10:00:00+09:00"), updated=99.0)]
    s, _ = make(recs)
    got: list[str] = []
    off = 0
    while True:
        page = s.list_notes(limit=3, offset=off, created_from="2024-08-21", created_to="2024-08-21")
        got += [i.id for i in page.items]
        assert page.total == 7
        if not page.hasMore:
            break
        off = page.nextOffset
    assert sorted(got) == [f"n{i:02d}" for i in range(7)]


def test_protected_notes_do_not_appear_under_a_date_filter():
    visible = [note("v", "Vis", created=_at("2024-08-21T10:00:00+09:00"))]
    hidden = [note("h", PROTECTED_MARK, created=_at("2024-08-21T10:00:00+09:00"))]
    s, _ = make(visible, hidden)
    page = s.list_notes(created_from="2024-08-21", created_to="2024-08-21")
    assert _ids(page) == ["v"] and PROTECTED_MARK not in page.model_dump_json()
    assert s.search_notes(PROTECTED_MARK, created_from="2024-08-21").total == 0


def test_item_has_created_at_with_local_offset_and_null_for_bad_values():
    s, _ = make(_dated())
    items = {i.id: i for i in s.list_notes().items}
    assert items["c-start"].createdAt == "2024-08-21T00:00:00.000+09:00"
    assert items["c-end"].createdAt == "2024-08-21T23:59:59.999+09:00"
    for k in ("nul", "nan"):
        assert items[k].createdAt is None and items[k].updatedAt is None


def test_all_times_use_the_injected_zone_everywhere():
    ny = ZoneInfo("America/New_York")
    s, _ = make([note("n1", "T")], tz=ny)
    it = s.list_notes().items[0]
    d = s.get_note("n1")
    assert it.updatedAt == d.updatedAt == "2023-11-14T17:15:23.456-05:00"
    assert it.createdAt == d.createdAt == "2023-11-14T17:13:20.000-05:00"
    assert s.get_source_status().checkedAt == "2023-11-14T17:13:20.000-05:00"


def test_version_token_is_independent_of_the_zone():
    a, _ = make([note("n1", "T")], tz=KST)
    b, _ = make([note("n1", "T")], tz=ZoneInfo("America/New_York"))
    assert a.get_note("n1").version == b.get_note("n1").version


def test_size_cap_still_holds_with_created_at(monkeypatch):
    monkeypatch.setattr(svc, "MAX_RESPONSE_BYTES", 3000)
    s, _ = make([note(f"n{i}", "T" * 400, tags=["t" * 100] * 3) for i in range(30)])
    page = s.list_notes(limit=30)
    assert page.hasMore and 0 < len(page.items) < 30
    assert len(page.model_dump_json().encode()) <= 3000


# --------------------------------------------- lenient mixed-range rejection (re-review 2)

SJ = ZoneInfo("America/St_Johns")  # 2009-11-01 00:01 NDT -> 23:01 NST: local midnight happens twice


def _sj_notes() -> list:
    return [
        note("sj-a", "A", created=_at("2009-11-01T02:30:30+00:00")),  # local 11-01 00:00:30-02:30
        note("sj-b", "B", created=_at("2009-11-01T03:00:00+00:00")),  # local 10-31 23:30-03:30
    ]


def test_st_johns_valid_mixed_ranges_are_not_rejected():
    s, _ = make(_sj_notes(), tz=SJ)
    page = s.list_notes(created_from="2009-11-01", created_to="2009-11-01T03:00Z")
    assert _ids(page) == ["sj-a"]
    page = s.list_notes(created_from="2009-11-01T02:30Z", created_to="2009-10-31")
    assert _ids(page) == ["sj-b"]
    # and the same on the updated side
    s.list_notes(updated_from="2009-11-01", updated_to="2009-11-01T03:00Z")


def test_seoul_reversed_mixed_ranges_stay_invalid_both_ways():
    s, _ = make()
    assert code(
        s.list_notes, created_from="2024-09-01", created_to="2024-08-01T23:59:59+09:00"
    ) == ("invalid_argument")
    assert code(s.list_notes, updated_from="2024-08-22T00:00+09:00", updated_to="2024-08-21") == (
        "invalid_argument"
    )


def test_mixed_boundary_at_the_exact_midnight_instants_in_seoul():
    s, _ = make()
    s.list_notes(created_from="2024-08-21", created_to="2024-08-21T00:00:00.000+09:00")  # == start
    assert code(
        s.list_notes, created_from="2024-08-21", created_to="2024-08-20T23:59:59.999+09:00"
    ) == ("invalid_argument")
    s.list_notes(created_from="2024-08-21T23:59:59.999+09:00", created_to="2024-08-21")
    assert code(
        s.list_notes, created_from="2024-08-22T00:00:00+09:00", created_to="2024-08-21"
    ) == ("invalid_argument")


def test_apia_skipped_date_mixed_is_lenient_but_clear_reversal_is_invalid():
    apia, _ = make(tz=ZoneInfo("Pacific/Apia"))
    # 2011-12-30 never existed: valid pair that simply matches nothing
    page = apia.list_notes(created_from="2011-12-30", created_to="2011-12-30T09:59:59Z")
    assert page.total == 0
    assert code(apia.list_notes, created_from="2011-12-30", created_to="2011-12-28T00:00Z") == (
        "invalid_argument"
    )


def test_gap_at_midnight_uses_the_more_generous_reading():
    sp = ZoneInfo("America/Sao_Paulo")  # 2018-11-04 00:00 does not exist (gap to 01:00)
    s, _ = make(tz=sp)
    s.list_notes(created_from="2018-11-04", created_to="2018-11-04T02:00:00Z")  # fold=1 reading
    assert code(s.list_notes, created_from="2018-11-04", created_to="2018-11-04T01:59:59Z") == (
        "invalid_argument"
    )


def test_new_york_overlap_hour_mixed_boundaries():
    ny, _ = make(tz=ZoneInfo("America/New_York"))
    ny.list_notes(created_from="2024-11-03", created_to="2024-11-03T06:30:00Z")
    ny.list_notes(created_from="2024-11-03T03:59:59Z", created_to="2024-11-02")  # before 00:00 EDT
    assert code(ny.list_notes, created_from="2024-11-03T05:30:00Z", created_to="2024-11-02") == (
        "invalid_argument"
    )
    ny.list_notes(created_from="2024-03-10", created_to="2024-03-10T05:00:00Z")  # spring day


def test_start_of_1970_dates_times_offsets_and_reversed_ranges_in_the_system_zone(monkeypatch):
    """W-01 re-review: Windows UTC+N lost these through localtime() before 1970-01-01T00:00Z."""
    import sys
    import time
    from datetime import datetime

    from upnote_mcp.timefilter import SystemLocalZone

    if hasattr(time, "tzset"):  # POSIX: force a zone east of UTC; Windows uses the host zone
        monkeypatch.setenv("TZ", "Asia/Seoul")
        time.tzset()
    try:
        off = int((datetime.fromtimestamp(86_400) - datetime(1970, 1, 1)).total_seconds()) - 86_400
        a, b = -off * 1000.0, (39_600 - off) * 1000.0  # local 00:00 and 11:00 on 1970-01-01
        s, _ = make(
            [note("a", "A", created=a, updated=a), note("b", "B", created=b, updated=b)],
            tz=SystemLocalZone(),
        )
        by_date = s.list_notes(created_from="1970-01-01", created_to="1970-01-01")
        by_time = s.list_notes(created_from="1970-01-01T00:00:00", created_to="1970-01-01T23:59:59")
        assert _ids(by_date) == _ids(by_time) == ["a", "b"]
        h, m = divmod(abs(off) // 60, 60)
        suffix = f"{'+' if off >= 0 else '-'}{h:02d}:{m:02d}"
        assert {i.id: i.createdAt for i in by_date.items}["a"] == f"1970-01-01T00:00:00.000{suffix}"
        assert code(s.list_notes, created_from="1970-01-02", created_to="1970-01-01T23:59:59") == (
            "invalid_argument"
        )
        assert isinstance(NoteService(FakeSource([]))._tz, SystemLocalZone) == (
            sys.platform == "win32"
        )
    finally:
        monkeypatch.undo()
        if hasattr(time, "tzset"):
            time.tzset()


# ----------------------------------------------------------------- I-02 search excerpts


def _hit(text: str, q: str, title: str = "T", **kw):
    s, _ = make([note("n1", title, text=text, **kw)])
    page = s.search_notes(q)
    return page.items[0] if page.items else None


def test_search_item_keeps_the_note_item_fields_and_adds_match_info():
    s, _ = make(
        [note("n1", "회의록", text="회의록\n본문에 키워드 하나", tags=["a"], notebooks=["nb"])]
    )
    item = s.search_notes("키워드").items[0]
    assert (item.id, item.title, item.preview) == ("n1", "회의록", "본문에 키워드 하나")
    assert (item.tags, item.notebookIds) == (["a"], ["nb"])
    assert (item.matchCount, item.snippets) == (1, ["회의록\n본문에 키워드 하나"])
    assert type(s.list_notes().items[0]).__name__ == "NoteItem"  # list_notes is unchanged


def test_match_is_literal_and_only_ascii_case_is_folded():
    assert _hit("Hello HELLO hello", "hELLo").matchCount == 3
    assert _hit("Éa éa", "é").matchCount == 1  # non-ASCII case is significant (only the lower é)
    assert _hit("ÀÁ", "àá").matchCount == 0
    for q in ("%", "_", "\\", "100%_"):
        assert _hit(f"a {q} b", q).matchCount == 1
    assert _hit("abc", "a_c") is None  # `_` is not a wildcard: no hit at all


def test_matches_do_not_overlap_and_run_left_to_right():
    assert _hit("aaaaa", "aa").matchCount == 2
    assert _hit("가나다 가나다", "가나").matchCount == 2


def test_title_or_summary_only_match_gives_zero_and_no_snippets():
    item = _hit("본문에는 없음", "제목어", title="제목어 포함")
    assert (item.matchCount, item.snippets) == (0, [])


def test_match_count_is_capped_at_999():
    item = _hit("x " * 1500, "x")
    assert item.matchCount == 999 and len(item.snippets) == 3  # unions stop at the 600 cap
    assert all(len(x) <= 600 for x in item.snippets)


def test_window_is_40_before_and_160_after_with_ellipses():
    text = "a" * 100 + "NEEDLE" + "b" * 300
    (snip,) = _hit(text, "needle").snippets
    assert snip == "…" + "a" * 40 + "NEEDLE" + "b" * 160 + "…"


def test_no_ellipsis_at_the_text_edges():
    assert _hit("앞NEEDLE뒤", "needle").snippets == ["앞NEEDLE뒤"]
    (snip,) = _hit("x" * 60 + "NEEDLE", "needle").snippets
    assert snip.startswith("…") and not snip.endswith("…")
    (snip,) = _hit("NEEDLE" + "y" * 400, "needle").snippets
    assert not snip.startswith("…") and snip.endswith("…")


def test_overlapping_and_touching_windows_merge_and_at_most_three_snippets():
    near = "ab" + "x" * 20 + "ab"
    assert len(_hit(near, "ab").snippets) == 1
    far = ("ab" + "." * 400) * 5
    item = _hit(far, "ab")
    assert item.matchCount == 5 and len(item.snippets) == 3
    # touching: end of window one == start of window two
    gap = 160 + 40
    touching = "ab" + "." * (gap - 2 + 0) + "ab"
    assert len(_hit(touching, "ab").snippets) == 1


def test_line_breaks_are_kept_in_the_excerpt():
    text = "2024.08.20 어제\n2024.08.21 오늘 한 일\n2024.08.22 내일"
    (snip,) = _hit(text, "2024.08.21").snippets
    assert "2024.08.21 오늘 한 일" in snip and "\n" in snip


def test_monthly_journal_note_search_finds_the_day_line():
    days = [f"2024.08.{d:02d} {d}일 기록 내용 {'가' * 300}" for d in range(1, 32)]
    item = _hit("\n".join(days), "2024.08.21")
    assert item.matchCount == 1
    assert "21일 기록 내용" in item.snippets[0]


def test_combining_mark_search_does_not_split_clusters():
    text = "x" * 50 + "é" + "y" * 10  # é as e + combining acute
    item = _hit(text, "e")  # query ends inside the cluster
    (snip,) = item.snippets
    assert "é" in snip and not snip.endswith("e")
    item = _hit("ab" + "é" * 3 + "z", "́")
    assert item.snippets[0].startswith("ab") or "é" in item.snippets[0]


def test_window_edges_never_cut_emoji_zwj_or_flags():
    family = "👨‍👩‍👧"
    text = "a" * 39 + family + "NEEDLE" + family + "b" * 200
    (snip,) = _hit(text, "needle").snippets
    assert snip.count(family) == 2 or (family in snip)  # clusters are whole
    for part in snip.replace("…", "").split("NEEDLE"):
        assert not part.startswith("‍") and not part.endswith("‍")
    flags = "🇰🇷🇺🇸🇯🇵"
    text = "q" * 30 + "NEEDLE" + flags * 40
    (snip,) = _hit(text, "needle").snippets
    tail = snip.removesuffix("…")[len("q" * 30 + "NEEDLE") :]
    assert len(tail) % 2 == 0  # regional indicators stay paired
    assert all(ord(c) < 0xD800 or ord(c) > 0xDFFF for c in snip)  # no lone surrogates


def test_one_snippet_is_at_most_600_code_points():
    text = ("ab" + "c" * 150) * 12  # windows keep merging into one long excerpt
    for item in (_hit(text, "ab"), _hit("q" * 200 + "z" * 700, "q" * 200)):
        assert all(len(x) <= 600 for x in item.snippets)
    item = _hit(text, "ab")
    assert len(item.snippets) == 3 and all(len(x) <= 600 for x in item.snippets)
    assert item.snippets[0].count("ab") >= 2  # merged while the union still fits


def test_search_page_totals_stay_consistent_when_the_cap_trims_items():
    long_tags = [f"t{i}" + "x" * 90 for i in range(50)]
    notes = [
        note(
            f"n{i:03}",
            f"n{i}",
            text="aa " + "q" * 3000 + "KEY" * 200,
            tags=long_tags,
            notebooks=[f"nb{j}" for j in range(50)],
            updated=2_000_000_000_000.0 - i,
        )
        for i in range(60)
    ]
    s, _ = make(notes)
    seen, off = [], 0
    while True:
        page = s.search_notes("key", limit=100, offset=off)
        assert page.total == 60 and len(page.model_dump_json().encode()) <= svc.MAX_RESPONSE_BYTES
        seen += [i.id for i in page.items]
        if not page.hasMore:
            assert page.nextOffset is None
            break
        assert page.nextOffset == off + len(page.items) and page.items
        off = page.nextOffset
    assert seen == [f"n{i:03}" for i in range(60)]


def test_oversized_single_item_shrinks_lists_then_snippets_then_fails(monkeypatch):
    text = ("key " + "z" * 300 + " ") * 3
    s, _ = make([note("n1", "T", text=text, tags=["t" * 100] * 50, notebooks=["n" * 100] * 50)])
    full = s.search_notes("key").items[0]
    assert len(full.snippets) == 3 and len(full.tags) == 50
    monkeypatch.setattr(svc, "MAX_RESPONSE_BYTES", 3_500)
    item = s.search_notes("key").items[0]  # lists shrink first, excerpts survive
    assert len(item.snippets) == 3 and len(item.tags) < 50
    monkeypatch.setattr(svc, "MAX_RESPONSE_BYTES", 700)
    item = s.search_notes("key").items[0]  # lists are empty, excerpts are dropped last
    assert item.tags == [] and item.notebookIds == [] and len(item.snippets) < 3
    assert item.matchCount == 3
    monkeypatch.setattr(svc, "MAX_RESPONSE_BYTES", 100)
    assert code(s.search_notes, "key") == "response_too_large"


def test_hidden_notes_do_not_leak_into_excerpts_or_totals():
    s, _ = make(
        [note("n1", "T", text="공개 SECRETWORD")],
        hidden=[note("h1", f"{PROTECTED_MARK}", text=f"{PROTECTED_MARK} SECRETWORD")],
    )
    page = s.search_notes("secretword")
    assert page.total == 1 and PROTECTED_MARK not in page.model_dump_json()
    assert s.search_notes(PROTECTED_MARK).total == 0


# ------------------------------------------------ I-02 review fixes (codex-main round 1)


def test_huge_cluster_before_the_match_keeps_the_whole_match():
    text = "a" + "́" * 650 + "needle" + "z" * 300
    item = _hit(text, "needle")
    (snip,) = item.snippets
    assert "needle" in snip and len(snip) <= 600
    assert snip.startswith("…needle")  # left context is dropped, not the match
    assert "́" not in snip  # the oversized cluster is not cut into pieces


def test_huge_cluster_after_the_match_drops_right_context():
    text = "abc needle" + "e" + "́" * 700 + "tail"
    item = _hit(text, "needl")  # ends before the cluster base 'e'
    (snip,) = item.snippets
    assert "needl" in snip and len(snip) <= 600
    assert all(len(x) <= 600 for x in item.snippets)


def test_match_inside_an_oversized_cluster_omits_the_excerpt_but_counts_it():
    text = "x" * 20 + "a" + "́" * 700 + "y" * 20
    item = _hit(text, "́́")
    assert item.matchCount == 350 and item.snippets == []  # cluster larger than the cap
    item = _hit(text, "a")
    assert item.matchCount == 1 and item.snippets == []  # 'a' belongs to the 701-cp cluster


def test_match_inside_a_cluster_that_fits_expands_to_whole_clusters():
    text = "x" * 20 + "é" + "y" * 20
    (snip,) = _hit(text, "e").snippets
    assert "é" in snip and not snip.endswith("e")


def test_sqlite_like_stops_at_the_first_nul():
    only_after = _hit("prefix\x00needle after NUL", "needle", title="needle in title")
    assert (only_after.matchCount, only_after.snippets) == (0, [])
    both = _hit("needle first\x00needle after", "needle")
    assert both.matchCount == 1 and both.snippets == ["needle first"]
    assert _hit("a needle\x00", "needle").snippets == ["a needle"]


def test_extended_hangul_jamo_clusters_are_not_split():
    lead = "ꥠꥡ"  # extended-A leading jamo pair forms one cluster
    text = "z" * 41 + lead + "z" * 39 + "needle" + "w" * 300
    (snip,) = _hit(text, "needle").snippets
    assert snip.startswith("…") and snip[1] != "ꥡ"
    assert svc._is_boundary(lead, 1) is False
    assert svc._is_boundary("ᄀᄀ", 1) is False  # classic L+L unchanged
    assert svc._is_boundary("ꥼᄀ", 1) is False
    assert svc._is_boundary("꥽ꥠ", 1) is True  # outside the extended-A L range


def test_lone_surrogate_in_an_excerpt_never_fails_the_page():
    text = "x" * 400 + " needle \ud800 after"  # beyond the 300-cp preview
    s, _ = make([note("n1", "T", text=text), note("n2", "T2", text="needle plain")])
    page = s.search_notes("needle")
    page.model_dump_json().encode("utf-8")  # serializable
    assert page.total == 2
    snippet = next(i for i in page.items if i.id == "n1").snippets[0]
    assert snippet.endswith("needle � after") and "\ud800" not in snippet


def test_pathological_cluster_input_stays_fast():
    import time

    text = "a" + "́" * 50_000 + "needle" + "z" * 100
    s, _ = make([note(f"n{i:03}", "T", text=text, updated=2e12 - i) for i in range(100)])
    start = time.perf_counter()
    page = s.search_notes("needle", limit=100)
    assert time.perf_counter() - start < 2.0  # generous: regression guard, not a benchmark
    assert page.items and all("needle" in i.snippets[0] for i in page.items)


# ------------------------------------------------ I-02 re-review 1 (codex-main)


def test_unexcerptable_first_match_does_not_drop_the_next_match_in_the_window():
    text = "a" + "\u0300" * 650 + "\u0301" + " gap " + "e\u0301"
    item = _hit(text, "\u0301")
    assert item.matchCount == 2
    assert len(item.snippets) == 1 and "e\u0301" in item.snippets[0]
    assert "\u0300" not in item.snippets[0]  # the oversized cluster is not cut


def test_snapped_windows_that_overlap_are_merged_not_duplicated():
    text = "probeX" + "z" * 159 + "a" + "\u0300" * 4 + "z" * 38 + "probeX" + "y" * 300
    item = _hit(text, "probeX")
    assert item.matchCount == 2 and len(item.snippets) == 1
    assert item.snippets[0].count("probeX") == 2


def test_windows_that_cannot_merge_within_the_cap_never_overlap():
    text = "".join(f"KEY{i}" + chr(ord("a") + i) * 330 for i in range(5))  # unique blocks
    item = _hit(text, "KEY")
    assert item.matchCount == 5 and 2 <= len(item.snippets) <= 3
    assert all(len(x) <= 600 for x in item.snippets)
    spans = []
    for snip in item.snippets:
        body = snip.removeprefix("…").removesuffix("…")
        at = text.find(body)
        assert at >= 0 and text.find(body, at + 1) == -1
        spans.append((at, at + len(body)))
    assert all(a_end <= b_start for (_, a_end), (b_start, _) in zip(spans, spans[1:], strict=False))


def test_at_most_three_successful_snippets_even_when_early_matches_are_skipped():
    big = "a" + "\u0301" * 700
    text = (big + " KEY ") * 2 + ("x" * 300 + "KEY") * 6
    item = _hit(text, "KEY")
    assert item.matchCount == 8 and len(item.snippets) == 3
    assert all("KEY" in x for x in item.snippets)


# ------------------------------------------------ I-02 re-review 2 (codex-main)


@pytest.mark.parametrize("marks", [8, 9, 40, 400])
def test_many_matches_in_one_oversized_cluster_do_not_end_the_search(marks):
    text = "a" + "̀" * 650 + "́" * marks + " gap é"
    item = _hit(text, "́")
    assert item.matchCount == marks + 1
    assert item.snippets == ["…e\u0301"]  # left context is the oversized cluster: dropped
    assert "̀" not in item.snippets[0]


def test_normal_match_after_several_oversized_clusters_is_still_found():
    big = "a" + "́" * 700
    text = (big + " ") * 6 + "tail KEY ok"
    item = _hit(text, "KEY")
    assert item.matchCount == 1 and item.snippets and "KEY ok" in item.snippets[0]
    text = (big + "̂") * 3 + "é end"
    item = _hit(text, "́")  # matches live inside three different huge clusters
    assert item.matchCount == 999  # capped; all counted matches sit in huge clusters
    assert item.snippets == []


def test_dead_zone_work_is_bounded_for_many_matches_in_huge_clusters():
    import time

    text = "a" + "́" * 50_000 + " z é"
    s, _ = make([note(f"n{i:03}", "T", text=text, updated=2e12 - i) for i in range(100)])
    start = time.perf_counter()
    page = s.search_notes("́", limit=100)
    assert time.perf_counter() - start < 2.0
    assert all(i.matchCount == 999 for i in page.items)
