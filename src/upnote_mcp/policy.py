"""Access policy (docs/PLAN.md section 3, SPEC F-07): one visibility decision per snapshot.

``compute_access`` reads every table it needs from ONE read transaction with fixed SQL, then
decides in memory which notes, notebooks and tags may be exposed. It is fail-closed:

* membership = ``lists`` ('notebooks_' rows, deleted=0) U ``organizers`` (deleted=0) U
  ``notebooks.notes``; ``notes.notebookLinks`` and non-'notebooks_' list rows are ignored;
* any protective evidence from any source hides the note; deleted relations are not
  membership but still count as protection signals / "membership unknown";
* corrupt membership or protection data raises ``SourceError("source_corrupt")`` (whole source).
"""

from __future__ import annotations

import json
import sqlite3
import unicodedata
from collections import Counter
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from upnote_mcp.records import SourceError

LISTS_PREFIX = "notebooks_"

_SQL_NOTES = "SELECT id, deleted, trashed, space, tagLinks FROM notes"
_SQL_NOTEBOOKS = (
    "SELECT id, title, deleted, inactive, locked, notes, childNotebooks, parent, space "
    "FROM notebooks"
)
_SQL_ORGANIZERS = "SELECT noteId, notebookId, deleted FROM organizers"
_SQL_LISTS = "SELECT id, deleted, content, space FROM lists"
_SQL_WORKSPACES = "SELECT id, name, deleted, locked FROM workspaces"
_SQL_TAGS = "SELECT title, deleted, inactive, space FROM tags"


def _corrupt() -> SourceError:
    return SourceError("source_corrupt", "UpNote data could not be verified")


def _flag(value: Any) -> bool:
    """Strict 0/1 flag; NULL or any other value means the state is unknown -> corrupt."""
    if type(value) is not int or value not in (0, 1):
        raise _corrupt()
    return value == 1


def valid_id(value: str) -> bool:
    """records.py id contract: 1-128 characters, no C0/C1 control characters or DEL."""
    return 1 <= len(value) <= 128 and not any(
        ord(c) < 0x20 or 0x7F <= ord(c) <= 0x9F for c in value
    )


def _is_zero(value: Any) -> bool:
    return type(value) is int and value == 0


def _opt_str(value: Any) -> str | None:
    if value is not None and not isinstance(value, str):
        raise _corrupt()
    return value


def _req_str(value: Any) -> str:
    if not isinstance(value, str):
        raise _corrupt()
    return value


def _id_list(raw: Any) -> list[str]:
    """JSON array of strings, else corrupt (NULL, '', invalid, non-array, mixed elements)."""
    if not isinstance(raw, str):
        raise _corrupt()
    try:
        value = json.loads(raw)
    except ValueError:
        raise _corrupt() from None
    if not isinstance(value, list) or not all(isinstance(x, str) for x in value):
        raise _corrupt()
    return value


@dataclass(frozen=True, slots=True)
class NotebookInfo:
    title: str
    parent_id: str | None  # only when that parent notebook is visible


@dataclass(frozen=True, slots=True)
class Access:
    visible_notes: frozenset[str]
    note_notebooks: dict[str, tuple[str, ...]]  # visible note -> visible notebooks, sorted
    note_tags: dict[str, tuple[str, ...]]  # visible note -> visible tag titles, sorted
    notebooks: dict[str, NotebookInfo]  # visible notebooks
    notebook_notes: dict[str, frozenset[str]]  # visible notebook -> visible notes
    tag_counts: dict[str, int]  # visible tag title (no '#') -> visible notes
    # visible notebook -> titles from the top level down when UpNote's URL scheme reaches
    # exactly this notebook by that path, else None (see ``_url_path``)
    notebook_paths: dict[str, tuple[str, ...] | None]
    # C-02 space safeguards (server-internal, never shown): a non-default space may exist
    # (an undeleted workspaces row, or an undeleted notebook row with a space), and every
    # notebook row id, hidden and deleted ones included
    other_spaces: bool
    notebook_ids: frozenset[str]


@dataclass(slots=True)
class _Nb:
    title: str
    deleted: bool
    inactive: bool
    locked: bool
    notes: list[str]
    children: list[str] | None
    parent: str | None
    space: str | None


@dataclass(slots=True)
class _Tag:
    title: str
    live: bool


def _title(value: Any) -> str:
    return value if isinstance(value, str) else ""


def _load_notebooks(con: sqlite3.Connection) -> dict[str, _Nb]:
    out: dict[str, _Nb] = {}
    for nid, title, deleted, inactive, locked, notes, children, parent, space in con.execute(
        _SQL_NOTEBOOKS
    ):
        nb_id = _req_str(nid)
        if inactive is None:
            inactive = 0  # NULL "inactive" is common for active notebooks; other junk is corrupt
        out[nb_id] = _Nb(
            title=_title(title),
            deleted=_flag(deleted),
            inactive=_flag(inactive),
            locked=_flag(locked),
            notes=_id_list(notes),
            children=None if children is None else _id_list(children),
            parent=_opt_str(parent) or None,  # '' and NULL are both roots
            space=_opt_str(space),
        )
    return out


def _chain(nb_id: str, nbs: dict[str, _Nb]) -> tuple[list[str], bool]:
    """Notebook then its ancestors via ``parent``; True when the chain is broken
    (missing parent, self-reference or cycle)."""
    seen: list[str] = []
    cur: str | None = nb_id
    while cur is not None:
        if cur in seen or cur not in nbs:
            return seen, True
        seen.append(cur)
        cur = nbs[cur].parent
    return seen, False


def _bad_step(title: str) -> bool:
    """A title the URL path cannot carry: empty, padded, holding '/' or a control/line char."""
    return (
        not title
        or title != title.strip()
        or "/" in title
        or any(unicodedata.category(c) in ("Cc", "Zl", "Zp") for c in title)
    )


def _url_path(
    nb_id: str,
    nbs: dict[str, _Nb],
    chain: list[str],
    clean: Callable[[str], bool],
    twins: Counter[tuple[str | None, str]],
) -> tuple[str, ...] | None:
    """Top-down titles for the URL ``notebook`` value, or None when the app could pick or
    create another notebook (C-02, PLAN section 3 item 12).

    The app walks the path and reuses a notebook with the same title under the same parent,
    else creates one. So every step must exist, be usable and be the ONLY undeleted notebook
    (hidden ones and other spaces included) with that title (case-folded) under its parent.
    """
    path: list[str] = []
    for x in reversed(chain):
        nb = nbs[x]
        if (
            not clean(x)
            or _bad_step(nb.title)
            or twins[(nb.parent, nb.title.strip().casefold())] != 1
        ):
            return None
        path.append(nb.title)
    return tuple(path)


def _tag_key(title: str) -> str:
    return title.removeprefix("#").casefold()


def compute_access(con: sqlite3.Connection, allowed_spaces: frozenset[str]) -> Access:  # noqa: C901, PLR0912, PLR0915
    # ---- workspaces / spaces --------------------------------------------------------
    workspaces: dict[str, tuple[str | None, bool, bool]] = {}
    for ws_id, name, deleted, locked in con.execute(_SQL_WORKSPACES):
        workspaces[_req_str(ws_id)] = (_opt_str(name), _flag(deleted), _flag(locked))
    name_counts = Counter(n for n, _, _ in workspaces.values() if n is not None)

    def space_ok(space: str | None) -> bool:
        if space is None:
            return True  # default space
        if space == "":
            return False  # never the default space and never a workspace id
        ws = workspaces.get(space)
        if ws is None:
            return False  # '' or unknown id is never the default space
        name, deleted, locked = ws
        return (
            name is not None
            and not deleted
            and not locked
            and name in allowed_spaces
            and name_counts[name] == 1
        )

    # ---- notebooks and hierarchy ----------------------------------------------------
    nbs = _load_notebooks(con)
    chains = {nb_id: _chain(nb_id, nbs) for nb_id in nbs}

    def chain_locked(nb_id: str) -> bool:
        return any(nbs[x].locked for x in chains[nb_id][0])

    claimed_bad: set[str] = set()  # childNotebooks as a protection signal (not an edge)
    for p_id, parent in nbs.items():
        if parent.children is None:
            continue
        locked_claimer = chain_locked(p_id)
        for c_id in parent.children:
            child = nbs.get(c_id)
            if child is None:
                continue
            if locked_claimer or (child.parent is not None and child.parent != p_id):
                claimed_bad.add(c_id)

    hard: dict[str, bool] = {}  # protective / unprovable: hide the notebook and its notes
    soft: dict[str, bool] = {}  # deleted/inactive here or above: not a usable membership

    def space_conflict(x: str) -> bool:  # a notebook and its parent live in different spaces
        parent = nbs[x].parent
        return parent in nbs and nbs[parent].space != nbs[x].space

    for nb_id in nbs:
        members, broken = chains[nb_id]
        hard[nb_id] = broken or any(
            nbs[x].locked or x in claimed_bad or not space_ok(nbs[x].space) or space_conflict(x)
            for x in members
        )
        soft[nb_id] = any(nbs[x].deleted or nbs[x].inactive or not valid_id(x) for x in members)

    # ---- membership sources (note id -> notebook ids) -------------------------------
    active: dict[str, set[str]] = {}
    removed: dict[str, set[str]] = {}  # deleted relations: protection signal only
    lists_space_bad: dict[str, set[str]] = {}

    def add(target: dict[str, set[str]], note: str, nb: str) -> None:
        target.setdefault(note, set()).add(nb)

    for nb_id, nb in nbs.items():
        for note in nb.notes:
            add(active, note, nb_id)
    for note_id, nb_id, deleted in con.execute(_SQL_ORGANIZERS):
        add(removed if _flag(deleted) else active, _req_str(note_id), _req_str(nb_id))
    for row_id, deleted, content, space in con.execute(_SQL_LISTS):
        row_id = _req_str(row_id)
        if not row_id.startswith(LISTS_PREFIX):
            continue  # activeNotebooks, bookmarkedNotes, templates, ... are not membership
        is_deleted = _flag(deleted)
        nb_id = row_id.removeprefix(LISTS_PREFIX)
        row_space = _opt_str(space)
        members = _id_list(content)
        for note in members:
            add(removed if is_deleted else active, note, nb_id)
            # a row whose space differs from its notebook's (or is '') is a protection signal,
            # deleted rows included
            if row_space == "" or (nb_id in nbs and nbs[nb_id].space != row_space):
                add(lists_space_bad, note, nb_id)

    # ---- tags -----------------------------------------------------------------------
    tags_by_key: dict[str, list[_Tag]] = {}
    for title, deleted, inactive, space in con.execute(_SQL_TAGS):
        if not isinstance(title, str):
            continue
        # state must be exactly integer 0: NULL/other means unknown -> hide the tag only
        live = _is_zero(deleted) and _is_zero(inactive) and space_ok(_opt_str(space))
        tags_by_key.setdefault(_tag_key(title), []).append(_Tag(title.removeprefix("#"), live))

    def visible_tag(link: str) -> str | None:
        cands = tags_by_key.get(_tag_key(link))
        if not cands or not all(c.live for c in cands):
            return None  # unknown, deleted or inactive (any same-key row is enough to hide)
        titles = sorted({c.title for c in cands})
        return link.removeprefix("#") if link.removeprefix("#") in titles else titles[0]

    # ---- notes ----------------------------------------------------------------------
    visible: set[str] = set()
    note_notebooks: dict[str, tuple[str, ...]] = {}
    note_tags: dict[str, tuple[str, ...]] = {}
    for note_id, deleted, trashed, space, tag_links in con.execute(_SQL_NOTES):
        note_id = _req_str(note_id)
        if not valid_id(note_id):
            continue  # id contract violated: never exposed
        is_deleted, is_trashed, note_space = _flag(deleted), _flag(trashed), _opt_str(space)
        if is_deleted or is_trashed or not space_ok(note_space):
            continue
        acts = active.get(note_id, set())
        gone = removed.get(note_id, set())
        refs = acts | gone
        if any(r not in nbs for r in refs):
            continue  # orphan notebook reference: its protection is unprovable
        if note_id in lists_space_bad:
            continue
        if any(hard[r] for r in refs):
            continue
        if any(nbs[r].space != note_space for r in acts):
            continue  # note and notebook disagree about the space
        usable = sorted(r for r in acts if not soft[r])
        if refs and not usable:
            continue  # only deleted/inactive/removed links: membership unknown, not uncategorized
        visible.add(note_id)
        note_notebooks[note_id] = tuple(usable)
        found: set[str] = set()
        if isinstance(tag_links, str):
            try:
                parsed = json.loads(tag_links)
            except ValueError:
                parsed = []
            for link in parsed if isinstance(parsed, list) else []:
                if isinstance(link, str) and (shown := visible_tag(link)) is not None:
                    found.add(shown)
        note_tags[note_id] = tuple(sorted(found))

    # ---- derived views over the visible set -----------------------------------------
    visible_nbs = {i for i in nbs if not hard[i] and not soft[i]}
    nb_notes: dict[str, set[str]] = {i: set() for i in visible_nbs}
    for note_id, nb_ids in note_notebooks.items():
        for nb_id in nb_ids:
            if nb_id in nb_notes:
                nb_notes[nb_id].add(note_id)
    tag_counts: Counter[str] = Counter()
    for tags in note_tags.values():
        tag_counts.update(tags)
    twins: Counter[tuple[str | None, str]] = Counter(
        (nb.parent, nb.title.strip().casefold()) for nb in nbs.values() if not nb.deleted
    )
    paths = {
        i: _url_path(i, nbs, chains[i][0], lambda x: x in visible_nbs, twins) for i in visible_nbs
    }
    infos = {
        i: NotebookInfo(nbs[i].title, nbs[i].parent if nbs[i].parent in visible_nbs else None)
        for i in visible_nbs
    }
    return Access(
        visible_notes=frozenset(visible),
        note_notebooks=note_notebooks,
        note_tags=note_tags,
        notebooks=infos,
        notebook_notes={k: frozenset(v) for k, v in nb_notes.items()},
        tag_counts=dict(tag_counts),
        notebook_paths=paths,
        other_spaces=any(not deleted for _, deleted, _ in workspaces.values())
        or any(nb.space and not nb.deleted for nb in nbs.values()),
        notebook_ids=frozenset(nbs),
    )
