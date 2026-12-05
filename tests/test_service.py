"""Service-layer tests against an in-memory NoteSource."""

from __future__ import annotations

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


def make(visible=None, hidden=None) -> tuple[NoteService, FakeSource]:
    src = FakeSource(visible or [note("n1")], hidden)
    return NoteService(src), src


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
    assert src.calls[-1] == ("list", None, 20, 0)


# ------------------------------------------------------------------- DTO mapping


def test_item_fields_and_iso_time_and_preview_drops_title_line():
    s, _ = make([note("n1", "Title", text="Title\nfirst body line", notebooks=["nb"], tags=["t"])])
    it = s.list_notes().items[0]
    assert it.updatedAt == "2023-11-14T22:15:23.456Z"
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
    assert st.connected and st.schemaOk and st.checkedAt.endswith("Z")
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
