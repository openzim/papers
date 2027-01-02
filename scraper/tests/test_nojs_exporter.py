"""Tests for No-JS fallback page generation."""

from unittest.mock import MagicMock

import pytest

from papers2zim.core.exporters.nojs_exporter import generate_noscript_pages
from papers2zim.core.index_builder import IndexBuilder
from papers2zim.core.models import CollectionRef, Creator, Work
from papers2zim.core.work_store import WorkStore


def _item_call(assembler: MagicMock, path: str):
    return next(
        call
        for call in assembler.add_item_for.call_args_list
        if call.kwargs["path"] == path
    )


def test_collection_pages_use_configured_label_and_collection_name():
    assembler = MagicMock(name="assembler")
    store = WorkStore()
    store.add(
        Work(
            id="42",
            source="opentextbooks",
            title="Book",
            creators=[Creator(id="1", display_name="Author")],
            collections=[CollectionRef(id="Computer/Science", name="Computer Science")],
        )
    )
    store.add(
        Work(
            id="43",
            source="opentextbooks",
            title="Other Book",
            creators=[Creator(id="1", display_name="Author")],
            collections=[CollectionRef(id="Law", name="Law")],
        )
    )

    generate_noscript_pages(
        formats=["pdf"],
        work_store=store,
        assembler=assembler,
        display_name="Open Textbook Library",
        collection_label="Subjects",
        indexes=IndexBuilder(store).build(display_name="Open Textbook Library"),
    )

    listing = _item_call(assembler, "noscript/collections.html").kwargs
    detail = _item_call(assembler, "noscript/collection_Computer/Science.html").kwargs
    assert "Subjects" in listing["content"]
    assert "Computer Science" in listing["content"]
    assert 'name="viewport"' in listing["content"]
    assert listing["title"] == "Subjects - Open Textbook Library"
    assert "Subjects: Computer Science" in detail["content"]
    assert 'name="viewport"' in detail["content"]
    assert detail["title"] == "Subjects: Computer Science"
    assert "collection_Computer%2FScience.html" in listing["content"]


@pytest.mark.parametrize(
    "collection_ids, advertised",
    [([], False), (["PR"], False), (["PR", "PZ"], True)],
)
def test_collections_are_advertised_only_with_several_collections(
    collection_ids: list[str], *, advertised: bool
):
    assembler = MagicMock(name="assembler")
    store = WorkStore()
    # one book per collection, and always at least one book
    for number, collection_id in enumerate(collection_ids or [None]):
        store.add(
            Work(
                id=str(number),
                source="test",
                title=f"Book {number}",
                creators=[Creator(id="1", display_name="Author")],
                collections=(
                    [CollectionRef(id=collection_id, name=collection_id)]
                    if collection_id
                    else []
                ),
            )
        )

    generate_noscript_pages(
        formats=["html"],
        work_store=store,
        assembler=assembler,
        display_name="Test Source",
        indexes=IndexBuilder(store).build(display_name="Test Source"),
    )

    pages = {
        call.kwargs["path"]: call.kwargs["content"]
        for call in assembler.add_item_for.call_args_list
        if call.kwargs["path"].endswith(".html")
    }
    assert ("noscript/collections.html" in pages) is advertised
    assert all(("collections.html" in page) is advertised for page in pages.values())


def test_book_format_links_are_url_encoded():
    assembler = MagicMock(name="assembler")
    store = WorkStore()
    store.add(
        Work(
            id="11",
            source="gutenberg",
            title="Alice's Adventures in Wonderland",
            creators=[Creator(id="1", display_name="Lewis Carroll")],
        )
    )

    generate_noscript_pages(
        formats=["html", "epub", "pdf"],
        work_store=store,
        assembler=assembler,
        display_name="Project Gutenberg",
        indexes=IndexBuilder(store).build(display_name="Project Gutenberg"),
    )

    page = _item_call(
        assembler, "noscript/book_alice-s-adventures-in-wonderland.html"
    ).kwargs["content"]
    assert "Alice%27s%20Adventures%20in%20Wonderland.11" in page
    assert "Alice%27s%20Adventures%20in%20Wonderland.11.epub" in page
    assert "Alice%27s%20Adventures%20in%20Wonderland.11.pdf" in page
    assert 'href="author_lewis-carroll.html"' in page
    assert "alice-s-adventures-in-wonderland" in page


def test_author_page_renders_bio_portrait_and_wikipedia_link():
    assembler = MagicMock(name="assembler")
    creator = Creator(
        id="68",
        display_name="Jane Austen",
        extra={
            "webpage_resource": "https://en.wikipedia.org/wiki/Jane_Austen",
            "bio": "An English novelist.",
            "portrait_path": "authors/68.webp",
        },
    )
    store = WorkStore()
    store.add(Work(id="1", source="gutenberg", title="Emma", creators=[creator]))

    generate_noscript_pages(
        formats=["html"],
        work_store=store,
        assembler=assembler,
        display_name="Project Gutenberg",
        indexes=IndexBuilder(store).build(display_name="Project Gutenberg"),
    )

    page = _item_call(assembler, "noscript/author_jane-austen.html").kwargs["content"]
    assert "authors/68.webp" in page
    assert "An English novelist." in page
    assert "en.wikipedia.org/wiki/Jane_Austen" in page


def _book_page(license_text: str | None) -> str:
    assembler = MagicMock(name="assembler")
    store = WorkStore()
    store.add(
        Work(
            id="7",
            source="wikisource",
            title="Old Book",
            creators=[Creator(id="1", display_name="Author")],
            license=license_text,
        )
    )

    generate_noscript_pages(
        formats=["html"],
        work_store=store,
        assembler=assembler,
        display_name="Wikisource",
        indexes=IndexBuilder(store).build(display_name="Wikisource"),
    )

    return _item_call(assembler, "noscript/book_old-book.html").kwargs["content"]


def test_book_page_shows_a_creative_commons_license_as_a_link():
    page = _book_page("http://creativecommons.org/licenses/by-sa/3.0")

    assert 'href="https://creativecommons.org/licenses/by-sa/3.0/"' in page
    assert "Creative Commons Attribution-ShareAlike 3.0 (CC BY-SA 3.0)" in page
    assert "http://creativecommons.org/licenses/by-sa/3.0<" not in page


def test_book_page_shows_an_unversioned_creative_commons_license_without_link():
    page = _book_page("Attribution-NonCommercial-ShareAlike")

    assert "Creative Commons Attribution-NonCommercial-ShareAlike (CC BY-NC-SA)" in page
    assert "creativecommons.org" not in page


def test_book_page_shows_other_licenses_as_the_source_gave_them():
    page = _book_page("Public domain in the USA.")

    assert "Public domain in the USA." in page
    assert "creativecommons.org" not in page
