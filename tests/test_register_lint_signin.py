"""The register lint over the pages only sign-in mode renders (roadmap item 55).

Item 22's lint pass (tests/test_rubric_screens.py) walks the rubric screens of a local-mode app.
Item 48 added sign-in-only surfaces that pass never reaches: an admin's read-only page for one
person's bindings and history, the admin's ``#people`` section, and the sentences the rubric pages
say only to a signed-in person. This runs the same element-by-element lint over them, in each state
they have, and shows by a planted sentence and a dropped page that the pass reads what it claims.

Reused, not copied: the lint itself (``lint_register``), the confidence vocabulary and the verbatim
values come from tests/test_rubric_screens.py; the sign-in harness, the fake people and the helpers
that give a person accepted bindings come from tests/test_per_user_bindings.py.

Pages that only sign-in mode renders and that no lint test reads are listed in roadmap item 55.
"""

# A fixture imported by name is redefined by every test that takes it as a parameter.
# ruff: noqa: F811
from __future__ import annotations

import shutil
from pathlib import Path

import pytest

from sightline.proposing import ProposingState
from sightline.rubric.accepted import BindingStore, owner_key, resolve_pack
from sightline.rubric.shipped import PACKS_DIR_ENV, packs_dir, shipped_pack
from sightline.voice.lint import default_register
from test_per_user_bindings import (  # noqa: F401  (``signin`` is a fixture)
    ADMIN,
    ALICE,
    BOB,
    MODEL,
    PACK,
    Client,
    accept_through_screen,
    accepted_by,
    answer,
    legacy_acceptance,
    make_set,
    name_of,
    paths_of,
    signin,
)
from test_rubric_screens import (
    CONFIDENCE,
    lint_register,
    main_of,
    text_of,
    verbatim,
)

CAROL = "fake-subject-carol-0004"

#: What ``signin_pages`` must render, by label. A page dropped from the walk drops its label.
PERSON_PAGES = ("person: accepted and reverted", "person: none accepted", "person: local")
ADMIN_PAGES = ("admin: rubrics", "admin: rubric with #people", "admin: person missing")
OTHER_PAGES = (
    "alice: rubrics",
    "alice: rubric",
    "bob: rubrics, another person is proposing",
    "bob: rubric, another person is proposing",
    "admin: people unreadable",
    "admin: person unreadable",
    "person: earlier build's rubric",
)
EXPECTED = PERSON_PAGES + ADMIN_PAGES + OTHER_PAGES

#: A sentence the register forbids, planted into a rendered page (never into a template).
PLANTED = (
    "Their bindings earn an overall score of 80%.",
    "Their course scores well.",
)


def keep(client: Client, subject: str, code: str, tag: str) -> str:
    """A proposal set binding ``code`` to ``tag``, over the bindings ``subject`` has in force."""
    paths = paths_of(client)
    pack = resolve_pack(PACK, paths, starter=subject).pack
    store = BindingStore(paths, subject, name=name_of(subject))
    return store.save_proposals(make_set(pack, {code: answer((tag, ""))}))


def accept_set(client: Client, subject: str, set_id: str) -> None:
    response = accept_through_screen(client, subject, set_id)
    assert response.status_code == 303, text_of(response.text)[:800]


def signin_pages(client: Client, monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> dict[str, str]:
    """Item 48's surfaces, rendered in each state they have, by label."""
    paths = paths_of(client)
    # Alice: acceptance 1 stands, acceptance 2 was reverted by entry 3.
    accepted_by(client, ALICE)
    accept_set(client, ALICE, keep(client, ALICE, "COAL 5", "alt_text"))
    reverted = client.as_(ALICE, "POST", f"/rubrics/{PACK}/revert", data={"acceptance": "2"})
    assert reverted.status_code in {200, 303}, text_of(reverted.text)[:800]
    assert [e.kind for e in BindingStore(paths, ALICE).history(PACK)] == [
        "accepted",
        "accepted",
        "reverted",
    ]
    accepted_by(client, BOB)
    # Carol only proposed: she is listed, with nothing accepted.
    keep(client, CAROL, "COAL 4", "course_schedule")
    # The local-mode user's record, from before sign-in was turned on.
    legacy_acceptance(paths)

    def page(subject: str, url: str) -> str:
        response = client.as_(subject, "GET", url)
        assert response.status_code == 200, (url, text_of(response.text)[:500])
        return response.text

    def person(key: str) -> str:
        return page(ADMIN, f"/rubrics/{PACK}/people/{key}")

    pages = {
        "person: accepted and reverted": person(owner_key(ALICE)),
        "person: none accepted": person(owner_key(CAROL)),
        "person: local": person("local"),
        "admin: rubrics": page(ADMIN, "/rubrics"),
        "admin: rubric with #people": page(ADMIN, f"/rubrics/{PACK}"),
        "alice: rubrics": page(ALICE, "/rubrics"),
        "alice: rubric": page(ALICE, f"/rubrics/{PACK}"),
    }
    missing = client.as_(ADMIN, "GET", f"/rubrics/{PACK}/people/{'0' * 48}")
    assert missing.status_code == 404
    pages["admin: person missing"] = missing.text

    # Somebody else is proposing: what Bob is told, on both pages that say so.
    registry = client.app.state.proposing  # type: ignore[attr-defined]
    registry._states[(ALICE, PACK)] = ProposingState(
        pack_id=PACK,
        pack_name=shipped_pack(PACK).name,
        model=MODEL,
        over=None,
        to_ask=67,
        asked=3,
        owner=ALICE,
        owner_name=name_of(ALICE),
    )
    pages["bob: rubrics, another person is proposing"] = page(BOB, "/rubrics")
    pages["bob: rubric, another person is proposing"] = page(BOB, f"/rubrics/{PACK}")
    for label in (
        "bob: rubrics, another person is proposing",
        "bob: rubric, another person is proposing",
    ):
        assert "Another person is proposing bindings for" in pages[label]
    registry._states.clear()

    # A rubric that this build ships differently from the one Alice accepted over.
    changed = tmp_path / "packs"
    shutil.copytree(packs_dir(), changed)
    target = changed / f"{PACK}.yaml"
    text = target.read_text(encoding="utf-8")
    assert "objectives_stated" in text
    target.write_text(text.replace("- objectives_stated", "- syllabus_presence", 1))
    monkeypatch.setenv(PACKS_DIR_ENV, str(changed))
    stale = person(owner_key(ALICE))
    assert "earlier build shipped" in stale
    pages["person: earlier build's rubric"] = stale
    monkeypatch.undo()

    # A record that cannot be read: the owner file of Bob is edited to name another subject.
    owner_file = paths.resolve("rubrics", PACK, "people", owner_key(BOB), "owner.json")
    original = owner_file.read_text(encoding="utf-8")
    owner_file.write_text(original.replace(BOB, ALICE), encoding="utf-8")
    listed = client.as_(ADMIN, "GET", f"/rubrics/{PACK}")
    assert listed.status_code == 200 and "cannot be read" in listed.text
    pages["admin: people unreadable"] = listed.text
    unreadable = client.as_(ADMIN, "GET", f"/rubrics/{PACK}/people/{owner_key(BOB)}")
    assert unreadable.status_code == 500 and "cannot be read" in unreadable.text
    pages["admin: person unreadable"] = unreadable.text
    owner_file.write_text(original, encoding="utf-8")
    return pages


def values_for(client: Client) -> list[str]:
    """The pack's own text and the rest of ``verbatim``, and every person's display name."""
    names = [name_of(s) for s in (ALICE, BOB, ADMIN, CAROL)]
    return verbatim(client) + names  # type: ignore[arg-type]


def read_signin_pages(client: Client, pages: dict[str, str]) -> dict[str, int]:
    """The lint over each page: how many elements it read, by label. A page's label has to be one
    of the expected ones, and every expected one has to have been walked and to have read text."""
    rules = default_register()
    values = values_for(client)
    counts = {label: lint_register(rules, html, values) for label, html in pages.items()}
    missing = [label for label in EXPECTED if label not in counts]
    assert missing == [], f"not walked: {missing}"
    silent = [label for label in EXPECTED if counts[label] == 0]
    assert silent == [], f"read nothing: {silent}"
    return counts


@pytest.fixture
def pages(signin: Client, monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> dict[str, str]:
    return signin_pages(signin, monkeypatch, tmp_path)


def test_the_register_lint_passes_over_every_signin_only_page(
    signin: Client, pages: dict[str, str]
) -> None:
    counts = read_signin_pages(signin, pages)
    # The person pages say more than a list does: their headings, the bindings' counts and every
    # history entry. Each state is read for real, not just reached.
    assert all(counts[label] >= 15 for label in PERSON_PAGES), counts
    assert sum(counts.values()) > 300, counts


def test_the_person_page_says_what_each_state_has(signin: Client, pages: dict[str, str]) -> None:
    """The states are the ones the item names, so the lint is not reading three copies of one."""
    reverted = text_of(pages["person: accepted and reverted"])
    assert "Acceptance 2" in reverted and "Reverted by entry 3" in reverted
    assert "Revert of acceptance 2" in reverted and "Acceptance 1" in reverted
    none = text_of(pages["person: none accepted"])
    assert "Nothing has been accepted or reverted" in none
    assert "use the shipped rubric's own bindings" in none
    local = text_of(pages["person: local"])
    assert "The local-mode user is Sightline's one user" in local
    people = text_of(pages["admin: rubric with #people"])
    assert "Other people's bindings" in people
    for subject in (ALICE, BOB, CAROL):
        assert name_of(subject) in people
    assert "(everything accepted before sign-in)" in people


@pytest.mark.parametrize("sentence", PLANTED)
def test_a_planted_sentence_in_a_rendered_person_page_is_reported(
    signin: Client, pages: dict[str, str], sentence: str
) -> None:
    rules = default_register()
    values = values_for(signin)
    html = pages["person: accepted and reverted"]
    # Planted into the page's HTML, as a paragraph and in a list item; no template is touched.
    for planted in (
        html.replace("</main>", f"<p>{sentence}</p></main>"),
        html.replace("</ol>", f"<li>{sentence}</li></ol>", 1),
    ):
        assert planted != html
        with pytest.raises(AssertionError):
            lint_register(rules, planted, values)
    # And the page as rendered is clean, so the failure above is the planted sentence's.
    assert lint_register(rules, html, values) > 0


def test_dropping_a_page_from_the_walk_fails_the_pass(
    signin: Client, pages: dict[str, str]
) -> None:
    """A mutant: the person page is no longer walked, and the pass refuses to call that a pass."""
    assert read_signin_pages(signin, pages)
    for label in PERSON_PAGES + ("admin: rubric with #people",):
        dropped = {k: v for k, v in pages.items() if k != label}
        with pytest.raises(AssertionError, match="not walked"):
            read_signin_pages(signin, dropped)
    # A page that renders but has no readable main reads nothing, and that fails too.
    emptied = {**pages, "person: local": "<main></main>"}
    with pytest.raises(AssertionError, match="read nothing"):
        read_signin_pages(signin, emptied)


def test_no_confidence_shaped_word_is_on_any_signin_only_page(
    signin: Client, pages: dict[str, str]
) -> None:
    for label, html in pages.items():
        assert CONFIDENCE.findall(main_of(html).text()) == [], label
    planted = pages["person: local"].replace(
        "</main>", "<p>Bindings ranked by strength.</p></main>"
    )
    assert sorted(w.lower() for w in CONFIDENCE.findall(main_of(planted).text())) == [
        "ranked",
        "strength",
    ]
