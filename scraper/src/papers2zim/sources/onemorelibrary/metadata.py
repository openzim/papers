"""One More Library book metadata parsed from individual book pages."""

import json
import re
from collections.abc import Iterable, Iterator
from pathlib import Path
from urllib.parse import urljoin, urlparse

import requests
from bs4 import BeautifulSoup, Tag

from papers2zim.constants import logger
from papers2zim.core.download_engine import DownloadEngine, is_fatal_http_error
from papers2zim.core.models import CollectionRef, Cover, Creator, Format, Work
from papers2zim.core.ports import MetadataPort, WorkRef
from papers2zim.core.utils import atomic_write_text
from papers2zim.sources.onemorelibrary.catalog import OML_SOURCE
from papers2zim.sources.onemorelibrary.languages import language_code

FORMAT_MEDIA_TYPES = {
    "epub": "application/epub+zip",
    "pdf": "application/pdf",
}
_AUTHOR_ID_RE = re.compile(r"-(\d+)$")
_BOOKS_SUFFIX_RE = re.compile(r"\s*\(\s*\d+\s*books?\s*\)\s*$", re.IGNORECASE)
_TAXONOMY_ROOTS = frozenset({"books", "livres", "languages", "langues"})
_LANGUAGE_ROOTS = frozenset({"languages", "langues"})
_LANGUAGE_ROOT_DEPTH = 2


def _text(node) -> str:
    return " ".join(node.get_text(" ", strip=True).split())


def _content_segments(href: str) -> list[str]:
    segments = [segment for segment in urlparse(href).path.split("/") if segment]
    if "index.php" in segments:
        segments = segments[segments.index("index.php") + 2 :]
    return segments


def _is_taxonomy_root(segments: list[str]) -> bool:
    if not segments:
        return True
    if len(segments) == 1:
        return segments[0] in _TAXONOMY_ROOTS
    return len(segments) == _LANGUAGE_ROOT_DEPTH and segments[0] in _LANGUAGE_ROOTS


def _breadcrumb_collection(soup: BeautifulSoup) -> CollectionRef | None:
    """Return the broad category above the book's own category in the breadcrumb."""
    items: list[tuple[Tag, list[str]]] = []
    for anchor in soup.select(".breadcrumb a[href]"):
        href = anchor.get("href")
        if isinstance(href, str):
            items.append((anchor, _content_segments(href)))
    if not items:
        return None
    anchor, segments = items[-2] if len(items) > 1 else items[-1]
    if _is_taxonomy_root(segments):
        anchor, segments = items[-1]
    if _is_taxonomy_root(segments):
        return None
    return CollectionRef(id=segments[-1], name=_text(anchor), kind="category")


def _row_values(soup: BeautifulSoup, container: str) -> dict[str, str]:
    values: dict[str, str] = {}
    for row in soup.select(f"{container} .row"):
        label = row.select_one(".row_label")
        value = row.select_one(".row_value")
        if label is None or value is None:
            continue
        key = _text(label).rstrip(":").strip()
        if key:
            values[key] = _text(value)
    return values


def _additional_details(
    soup: BeautifulSoup,
) -> tuple[dict[str, str], list[CollectionRef]]:
    """Read the ``.additional`` block once, returning its values and categories."""
    values: dict[str, str] = {}
    collections: list[CollectionRef] = []
    for row in soup.select(".additional .row"):
        label = row.select_one(".row_label")
        value = row.select_one(".row_value")
        if label is None or value is None:
            continue
        key = _text(label).rstrip(":").strip()
        if not key:
            continue
        if key == "In categories":
            for link in value.select("a[href]"):
                href = link.get("href")
                if not isinstance(href, str):
                    continue
                collections.append(
                    CollectionRef(
                        id=urlparse(href).path.rstrip("/").rsplit("/", 1)[-1],
                        name=_text(link),
                        kind="category",
                    )
                )
            continue
        values[key] = _text(value)
    return values, collections


def _creator(soup: BeautifulSoup) -> Creator | None:
    anchor = soup.select_one(".profile_name_data h2 a.profile_name")
    if anchor is None:
        anchor = soup.select_one(".profile_name_data a.profile_name")
    if anchor is None:
        return None
    name = _BOOKS_SUFFIX_RE.sub("", _text(anchor)).strip()
    if not name:
        return None
    href = anchor.get("href")
    author_id = None
    last_name = None
    if isinstance(href, str):
        match = _AUTHOR_ID_RE.search(urlparse(href).path)
        if match is not None:
            author_id = match.group(1)
        slug = _AUTHOR_ID_RE.sub("", urlparse(href).path.rstrip("/").rsplit("/", 1)[-1])
        parts = [part for part in slug.split("-") if part]
        if parts:
            last_name = parts[-1].title()
    wikipedia = soup.select_one(".row_wikipedia a[href]")
    wikipedia_url = wikipedia.get("href") if wikipedia is not None else None
    return Creator(
        id=author_id or name.casefold().replace(" ", "-"),
        display_name=name,
        sort_name=last_name,
        extra={
            "author_url": href if isinstance(href, str) else None,
            "wikipedia_url": wikipedia_url if isinstance(wikipedia_url, str) else None,
        },
    )


def _formats(soup: BeautifulSoup, page_url: str) -> tuple[list[Format], int]:
    formats: list[Format] = []
    hits_total = 0
    for size_info in soup.select(".attachments .djc_filesize"):
        row = size_info.find_parent(class_="row")
        if row is None:
            continue
        link = row.select_one("a[href*='fid=']")
        if link is None:
            continue
        href = link.get("href")
        if not isinstance(href, str):
            continue
        parts = [part.strip() for part in _text(size_info).split("|")]
        if not parts:
            continue
        format_name = parts[0].lower()
        if len(parts) >= 3:  # noqa: PLR2004  "epub | 9.72 KB | 440 hits"
            hits = re.sub(r"\D", "", parts[-1])
            if hits:
                hits_total += int(hits)
        media_type = FORMAT_MEDIA_TYPES.get(format_name)
        if media_type is None:
            continue
        formats.append(
            Format(
                name=format_name,
                media_type=media_type,
                url=urljoin(page_url, href),
            )
        )
    return formats, hits_total


def _cover_url(soup: BeautifulSoup, page_url: str) -> str | None:
    image = soup.select_one("#djc_mainimage[src]")
    if image is not None and isinstance(image.get("src"), str):
        return urljoin(page_url, str(image["src"]))
    meta = soup.select_one("meta[property='og:image'][content]")
    if meta is not None and isinstance(meta.get("content"), str):
        return urljoin(page_url, str(meta["content"]))
    return None


def _json_ld_nodes(soup: BeautifulSoup) -> list[dict]:
    nodes: list[dict] = []
    for script in soup.select("script[type='application/ld+json']"):
        try:
            payload = json.loads(script.get_text())
        except TypeError, ValueError:
            continue
        if isinstance(payload, dict) and isinstance(payload.get("@graph"), list):
            candidates = payload["@graph"]
        else:
            candidates = [payload]
        nodes.extend(node for node in candidates if isinstance(node, dict))
    return nodes


def _json_ld_node(soup: BeautifulSoup, kind: str) -> dict | None:
    for node in _json_ld_nodes(soup):
        if node.get("@type") == kind:
            return node
    return None


def _current_creator(book: dict) -> Creator | None:
    author = book.get("author")
    if isinstance(author, list):
        author = author[0] if author else None
    if not isinstance(author, dict):
        return None
    name = _BOOKS_SUFFIX_RE.sub("", str(author.get("name") or "")).strip()
    if not name:
        return None
    author_url = author.get("url")
    author_id = None
    last_name = None
    if isinstance(author_url, str):
        match = _AUTHOR_ID_RE.search(urlparse(author_url).path)
        if match is not None:
            author_id = match.group(1)
        slug = _AUTHOR_ID_RE.sub(
            "", urlparse(author_url).path.rstrip("/").rsplit("/", 1)[-1]
        )
        parts = [part for part in slug.split("-") if part]
        if parts:
            last_name = parts[-1].title()
    same_as = author.get("sameAs")
    wikipedia_url = None
    if isinstance(same_as, list):
        wikipedia_url = next(
            (
                link
                for link in same_as
                if isinstance(link, str) and "wikipedia.org" in link
            ),
            None,
        )
    return Creator(
        id=author_id or name.casefold().replace(" ", "-"),
        display_name=name,
        sort_name=last_name,
        extra={
            "author_url": author_url if isinstance(author_url, str) else None,
            "wikipedia_url": wikipedia_url,
        },
    )


def _current_collection(soup: BeautifulSoup, ref: WorkRef) -> CollectionRef | None:
    breadcrumb = _json_ld_node(soup, "BreadcrumbList")
    items = breadcrumb.get("itemListElement") if breadcrumb else None
    candidates: list[tuple[int, str, str]] = []
    if isinstance(items, list):
        for item in items:
            if not isinstance(item, dict):
                continue
            name = str(item.get("name") or "").strip()
            url = item.get("item")
            if not name or not isinstance(url, str):
                continue
            segments = [segment for segment in urlparse(url).path.split("/") if segment]
            if "books" not in segments:
                continue
            depth = len(segments) - segments.index("books")
            if depth <= 1:
                continue
            candidates.append((depth, " ".join(name.split()), url))
    if not candidates:
        if ref.extra.get("category_id"):
            return CollectionRef(
                id=str(ref.extra["category_id"]),
                name=str(ref.extra.get("category_name") or ref.extra["category_id"]),
                kind="category",
            )
        return None
    _, name, url = min(candidates, key=lambda candidate: candidate[0])
    return CollectionRef(
        id=urlparse(url).path.rstrip("/").rsplit("/", 1)[-1],
        name=name,
        kind="category",
    )


def _current_formats(book: dict, page_url: str) -> list[Format]:
    formats: list[Format] = []
    seen: set[str] = set()
    encodings = book.get("encoding")
    if not isinstance(encodings, list):
        return formats
    media_type_formats = {value: key for key, value in FORMAT_MEDIA_TYPES.items()}
    for encoding in encodings:
        if not isinstance(encoding, dict):
            continue
        encoding_format = encoding.get("encodingFormat")
        if not isinstance(encoding_format, str):
            continue
        format_name = media_type_formats.get(encoding_format)
        url = encoding.get("contentUrl")
        if format_name is None or not isinstance(url, str) or format_name in seen:
            continue
        seen.add(format_name)
        formats.append(
            Format(
                name=format_name,
                media_type=FORMAT_MEDIA_TYPES[format_name],
                url=urljoin(page_url, url),
            )
        )
    return formats


def _parse_current_page(
    soup: BeautifulSoup,
    book: dict,
    ref: WorkRef,
    source_url: str,
    title: str,
) -> Work:
    """Parse a book page of the redesigned One More Library site."""
    language_node = soup.select_one("#descargar[data-lengua]")
    raw_language = (
        str(language_node.get("data-lengua"))
        if language_node is not None and language_node.get("data-lengua")
        else book.get("inLanguage")
    )
    language_name = None
    code = None
    if isinstance(raw_language, str) and raw_language.strip():
        value = raw_language.strip()
        if re.fullmatch(r"[A-Za-z]{2,3}(?:-[A-Za-z0-9]+)*", value):
            code = value.split("-", 1)[0].lower()
            language_name = ref.extra.get("language_name")
        else:
            language_name = value
            code = language_code(value)
    if code is None:
        code = language_code(ref.extra.get("language_name"))
    if language_name is None:
        language_name = ref.extra.get("language_name")
    if code is None:
        sibling = soup.select_one(".ti1 p")
        if sibling is not None:
            match = re.match(r"In\s+([^,]+)", _text(sibling))
            if match is not None:
                language_name = language_name or match.group(1).strip()
                code = language_code(language_name)

    description_node = soup.select_one("meta[name='description'][content]")
    translation = book.get("translator")
    translator = (
        str(translation.get("name"))
        if isinstance(translation, dict) and translation.get("name")
        else None
    )
    creator = _current_creator(book)
    collection = _current_collection(soup, ref)
    raw_cover = book.get("image")
    cover_url: str | None = raw_cover if isinstance(raw_cover, str) else None
    if cover_url is None:
        meta = soup.select_one("meta[property='og:image'][content]")
        content = meta.get("content") if meta is not None else None
        cover_url = content if isinstance(content, str) else None

    return Work(
        id=str(ref.id),
        source=OML_SOURCE,
        title=title or str(book.get("name") or "Untitled"),
        creators=[creator] if creator is not None else [],
        languages=[code] if code else [],
        license=str(book.get("license") or "Public domain"),
        formats=_current_formats(book, source_url),
        cover=(Cover(source_url=urljoin(source_url, cover_url)) if cover_url else None),
        collections=[collection] if collection is not None else [],
        description=(
            ref.extra.get("description")
            or (
                str(description_node.get("content"))
                if description_node is not None
                else None
            )
        ),
        published=(
            str(book["datePublished"])
            if isinstance(book.get("datePublished"), str)
            else None
        ),
        source_url=source_url,
        extra={
            "book_id": str(ref.id),
            "language_name": language_name,
            "translator": translator,
            "edition": book.get("bookEdition"),
            "notes": None,
            "last_revision": None,
            "author_url": (
                urljoin(source_url, str(creator.extra["author_url"]))
                if creator is not None and creator.extra.get("author_url")
                else None
            ),
        },
    )


def parse_book_page(
    html: str | bytes, ref: WorkRef, page_url: str | None = None
) -> Work | None:
    """Parse one book page into a :class:`Work`."""
    soup = BeautifulSoup(html, "html.parser")
    title_node = soup.select_one(".title_top h1") or soup.select_one("h1")
    if title_node is None:
        return None
    title = _text(title_node)
    source_url = page_url or ref.extra.get("source_url")
    if not isinstance(source_url, str) or not source_url:
        return None
    book = _json_ld_node(soup, "Book")
    if book is not None:
        return _parse_current_page(soup, book, ref, source_url, title)

    details = _row_values(soup, ".custom_det")
    additional, listed_categories = _additional_details(soup)
    language_node = soup.select_one(".title_top .type_button")
    language_name = (
        _text(language_node)
        if language_node is not None
        else ref.extra.get("language_name")
    )
    code = language_code(language_name)
    if language_name and code is None:
        logger.debug("Unknown One More Library language label: %s", language_name)

    formats, hits = _formats(soup, source_url)
    collection = _breadcrumb_collection(soup)
    if collection is None and listed_categories:
        collection = listed_categories[0]
    if collection is None and ref.extra.get("category_id"):
        collection = CollectionRef(
            id=str(ref.extra["category_id"]),
            name=str(ref.extra.get("category_name") or ref.extra["category_id"]),
            kind="category",
        )
    collections = [collection] if collection is not None else []

    creator = _creator(soup)
    cover = _cover_url(soup, source_url)
    license_name = details.get("License") or "Public domain"

    return Work(
        id=str(additional.get("Book ID") or ref.id),
        source=OML_SOURCE,
        title=title or ref.extra.get("title") or "Untitled",
        creators=[creator] if creator is not None else [],
        languages=[code] if code else [],
        license=license_name,
        formats=formats,
        cover=Cover(source_url=cover) if cover else None,
        collections=collections,
        popularity=hits or None,
        description=ref.extra.get("description") or None,
        published=details.get("Year of first publication"),
        source_url=source_url,
        extra={
            "book_id": str(additional.get("Book ID") or ref.id),
            "language_name": language_name,
            "translator": details.get("Translator"),
            "edition": details.get("Edition"),
            "notes": details.get("Notes"),
            "last_revision": details.get("Last revision"),
            "author_url": (
                urljoin(source_url, creator.extra["author_url"])
                if creator is not None and creator.extra.get("author_url")
                else None
            ),
        },
    )


class OnemorelibraryMetadata(MetadataPort):
    """Fetch and parse One More Library book pages."""

    def __init__(
        self,
        base_url: str,
        *,
        engine: DownloadEngine,
        cache_dir: Path | None = None,
    ):
        self._base_url = base_url.rstrip("/")
        self._engine = engine
        self._cache_dir = (
            cache_dir.resolve() / "onemorelibrary_metadata" if cache_dir else None
        )
        if self._cache_dir:
            self._cache_dir.mkdir(parents=True, exist_ok=True)

    def fetch(self, refs: Iterable[WorkRef]) -> Iterator[Work]:
        for ref in refs:
            source_url = ref.extra.get("source_url")
            if not isinstance(source_url, str) or not source_url:
                logger.warning("One More Library book #%s has no source URL", ref.id)
                continue
            html = self._fetch_page(ref.id, source_url)
            if html is None:
                continue
            work = parse_book_page(html, ref, source_url)
            if work is None:
                logger.warning(
                    "One More Library book #%s has no parsable title, skipping",
                    ref.id,
                )
                continue
            yield work

    def _fetch_page(self, book_id: str, url: str) -> str | None:
        cache_path = self._cache_dir / f"{book_id}.html" if self._cache_dir else None
        if cache_path and cache_path.exists():
            try:
                logger.debug("Using cached One More Library metadata for #%s", book_id)
                return cache_path.read_text(encoding="utf-8")
            except OSError:
                pass
        try:
            content = self._engine.fetch_bytes(url)
        except requests.RequestException as exc:
            if is_fatal_http_error(exc):
                logger.warning(
                    "One More Library book #%s not found at %s, skipping",
                    book_id,
                    url,
                )
                return None
            raise
        html = content.decode("utf-8", errors="replace")
        if cache_path:
            atomic_write_text(cache_path, html)
        return html
