"""Invented English sample database for reviewers (D-07 R1-1). Never real data.

Separate from the test fixture ``synthetic_db.py`` (which is Korean, marker-laden and dated
2025-01-01 throughout): this one carries the search terms, titles and dates that
``docs/REVIEWER.md`` walks through. Same schema writer, fixed timestamps and no randomness, so
the same code produces the same bytes (the release records the sha256).

    uv run python -m tests.fixtures.sample_db /path/to/upnote-mcp-sample-db.sqlite3

The target must not exist; an existing file or symlink is never overwritten.
"""

from __future__ import annotations

import sys
from datetime import UTC, datetime
from pathlib import Path

from tests.fixtures.synthetic_db import _Db

DEMO_DATE = "2024-08-21"  # REVIEWER steps 3 and 5
SYNC_TITLE = "Weekly Team Sync"  # REVIEWER step 4
OPEN_NOTEBOOKS = {"sample-nb-work": "Work Notes", "sample-nb-travel": "Travel Plans"}
LOCKED_NOTEBOOK = ("sample-nb-private", "Private Journal")
LOCKED_WORD = "confidential-diary"  # appears only in the locked notebook; must never be returned
TAGS = ("meeting", "travel", "recipe", "ideas")


def _ms(year: int, month: int, day: int, hour: int = 12) -> float:
    """Epoch ms of a UTC instant. Noon UTC keeps the local calendar date the same from UTC-12 to
    UTC+11, so 'created on 2024-08-21' holds for reviewers in almost every time zone."""
    return datetime(year, month, day, hour, tzinfo=UTC).timestamp() * 1000


# id, title, text, (y, m, d), notebook id or None, tags
_NOTES: tuple[tuple[str, str, str, tuple[int, int, int], str | None, tuple[str, ...]], ...] = (
    (
        "sample-note-01",
        SYNC_TITLE,
        "Weekly Team Sync, 2024-08-21. Agenda: release checklist, onboarding docs, review "
        "rotation. Decision: ship the beta on Friday. Action: Maya updates the roadmap.",
        (2024, 8, 21),
        "sample-nb-work",
        ("meeting",),
    ),
    (
        "sample-note-02",
        "Lisbon trip itinerary",
        "Flight lands 2024-08-21 at 09:40. Check in at the hostel, then walk to the old town. "
        "Dinner reservation at 20:00. Remember the train pass and a power adapter.",
        (2024, 8, 19),
        "sample-nb-travel",
        ("travel",),
    ),
    (
        "sample-note-03",
        "Packing list",
        "Passport, charger, rain jacket, notebook, sunscreen, reusable water bottle.",
        (2024, 8, 18),
        "sample-nb-travel",
        ("travel",),
    ),
    (
        "sample-note-04",
        "Project kickoff notes",
        "Kickoff on 2024-06-03. Goals: a simple search feature, clear error messages, and a "
        "short user guide. Risks: tight schedule and unclear ownership of the docs.",
        (2024, 6, 3),
        "sample-nb-work",
        ("meeting",),
    ),
    (
        "sample-note-05",
        "Retrospective ideas",
        "What went well: quick reviews. What to improve: fewer meetings, written agendas. "
        "Try a shared decision log next quarter.",
        (2024, 7, 12),
        "sample-nb-work",
        ("meeting", "ideas"),
    ),
    (
        "sample-note-06",
        "Tomato soup recipe",
        "Roast tomatoes, onion and garlic for 30 minutes. Blend with vegetable stock, season "
        "with salt, pepper and basil. Serves four.",
        (2024, 5, 14),
        None,
        ("recipe",),
    ),
    (
        "sample-note-07",
        "Sourdough starter log",
        "Day 1: flour and water. Day 3: bubbles appear. Day 7: doubles in six hours, ready to "
        "bake. Feed daily with equal weights of flour and water.",
        (2024, 4, 2),
        None,
        ("recipe",),
    ),
    (
        "sample-note-08",
        "Book list",
        "To read: a history of maps, a field guide to birds, a novel set in Lisbon.",
        (2024, 3, 9),
        None,
        ("ideas",),
    ),
    (
        "sample-note-09",
        "Gift ideas",
        "A hand-drawn map for Sam, a plant for the office, a cookbook for Alex.",
        (2024, 10, 5),
        None,
        ("ideas",),
    ),
    (
        "sample-note-10",
        "Meeting follow-ups",
        "Send the agenda before each sync. Share notes within a day. Archive decisions in the "
        "wiki. Next sync: 2024-08-28.",
        (2024, 8, 22),
        "sample-nb-work",
        ("meeting",),
    ),
    (
        "sample-note-11",
        "Learning goals",
        "Practice a short daily stretch, read twenty pages, and cook one new recipe each week.",
        (2024, 1, 8),
        None,
        (),
    ),
    (
        "sample-note-12",
        "Weekend hike",
        "Trailhead at 08:00, about 12 km, bring water and snacks. Check the weather the night "
        "before and tell a friend the route.",
        (2024, 9, 14),
        "sample-nb-travel",
        ("travel",),
    ),
    (
        "sample-note-13",
        "Reading diary",
        f"Locked on purpose: {LOCKED_WORD}. This note sits in a locked notebook and must never "
        "appear in any result.",
        (2024, 8, 21),
        LOCKED_NOTEBOOK[0],
        (),
    ),
    (
        "sample-note-14",
        "Private thoughts",
        f"Also locked: {LOCKED_WORD}, written on {DEMO_DATE}. Hidden together with its notebook.",
        (2024, 8, 21),
        LOCKED_NOTEBOOK[0],
        (),
    ),
)


def build_sample_db(path: Path) -> Path:
    """Write the sample database as a NEW file at ``path`` and return it."""
    d = _Db()
    for nb_id, title in OPEN_NOTEBOOKS.items():
        d.notebook(nb_id, title)
    d.notebook(LOCKED_NOTEBOOK[0], LOCKED_NOTEBOOK[1], locked=1)
    for tag in TAGS:
        d.tag(f"sample-tag-{tag}", tag)
    for note_id, title, text, (y, m, day), nb_id, tags in _NOTES:
        when = _ms(y, m, day)
        d.note(
            note_id,
            title,
            text,
            tags=list(tags),
            createdAt=when,
            updatedAt=when + 3_600_000,
            syncedAt=when + 3_600_000,
        )
        if nb_id:
            d.member(note_id, org=[nb_id], nb=[nb_id])
    return d.write(path)


def main(argv: list[str]) -> int:
    if len(argv) != 2:
        print("usage: python -m tests.fixtures.sample_db <new-file.sqlite3>", file=sys.stderr)
        return 2
    print(build_sample_db(Path(argv[1])))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
