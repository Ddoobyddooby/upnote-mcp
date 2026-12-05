"""Structure checks for the synthetic HTML/text samples (T-02)."""

from __future__ import annotations

from html.parser import HTMLParser

import pytest

from tests.fixtures.html_samples import FORBIDDEN_IN_OUTPUT, SAMPLES

VOID = {"br", "img", "hr", "input", "col", "meta", "link"}


class _Collect(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.tags: set[str] = set()
        self.stack: list[str] = []
        self.errors: list[str] = []

    def handle_starttag(self, tag, attrs):
        self.tags.add(tag)
        if tag not in VOID:
            self.stack.append(tag)

    def handle_endtag(self, tag):
        if tag in VOID:
            return
        if not self.stack or self.stack.pop() != tag:
            self.errors.append(tag)


def _parse(html: str) -> _Collect:
    p = _Collect()
    p.feed(html)
    p.close()
    return p


@pytest.mark.parametrize("name", sorted(SAMPLES))
def test_well_formed(name):
    p = _parse(SAMPLES[name]["html"])
    assert not p.errors and not p.stack


@pytest.mark.parametrize("name", sorted(SAMPLES))
def test_declared_tags_present(name):
    s = SAMPLES[name]
    assert set(s["tags"]) <= _parse(s["html"]).tags


@pytest.mark.parametrize("name", sorted(SAMPLES))
def test_markers_split_between_html_and_text(name):
    s = SAMPLES[name]
    text = s["text"] or ""
    for m in s["hidden_markers"]:
        assert m in s["html"]
        if m.startswith("SYNTH-"):
            assert m not in text
    for m in s["control_markers"]:
        assert m in s["html"]
        assert m in text


def test_null_and_empty_text_cases_have_html():
    assert SAMPLES["null_text_nonempty_html"]["text"] is None
    assert SAMPLES["empty_text_nonempty_html"]["text"] == ""
    for k in ("null_text_nonempty_html", "empty_text_nonempty_html"):
        assert SAMPLES[k]["html"].strip()


def test_text_starts_with_title_line():
    for name, s in SAMPLES.items():
        if s["text"]:
            assert s["text"].split("\n")[0] in s["html"], name


def test_structure_cases_cover_required_elements():
    covered = {t for s in SAMPLES.values() for t in s["tags"]}
    assert {"h2", "table", "pre", "code", "img", "a", "ul", "ol", "li", "br"} <= covered
    assert 'data-checked="true"' in SAMPLES["nested_list_and_checklist"]["html"]
    assert "data-note-id" in SAMPLES["internal_note_link"]["html"]


def test_forbidden_list_is_synthetic_and_nonempty():
    assert FORBIDDEN_IN_OUTPUT
    assert all(m.startswith("SYNTH-") for m in FORBIDDEN_IN_OUTPUT)


def test_no_real_hosts():
    for s in SAMPLES.values():
        for part in s["html"].split("http")[1:]:
            assert part.startswith(("s://example.com", "://example.com"))
