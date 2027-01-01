"""Tests for One More Library book-page metadata parsing."""

from papers2zim.core.download_engine import DownloadEngine
from papers2zim.core.ports import WorkRef
from papers2zim.sources.onemorelibrary.metadata import (
    OnemorelibraryMetadata,
    parse_book_page,
)

PAGE_URL = (
    "https://onemorelibrary.com/index.php/en/books/arts/book/art-232/on-beauty-2833"
)

BREADCRUMB = """  <ul class="breadcrumb">
    <li>You are here:</li>
    <li><a class="pathway" href="/index.php/en/books">Books</a></li>
    <li><a class="pathway" href="/index.php/en/books/arts">Arts</a></li>
    <li><a class="pathway" href="/index.php/en/books/arts/art-232">Art</a></li>
  </ul>
"""

LANGUAGE_BREADCRUMB = """  <ul class="breadcrumb">
    <li>You are here:</li>
    <li><a class="pathway" href="/index.php/en/languages">Languages</a></li>
    <li><a class="pathway" href="/index.php/en/languages/french">French</a></li>
    <li><a class="pathway" href="/index.php/en/languages/french/litterature-146">
      Littérature</a></li>
    <li><a class="pathway"
      href="/index.php/en/languages/french/litterature-anglaise-179">
      Littérature anglaise</a></li>
  </ul>
"""

CATEGORIES_ROW = """    <div class="row"><span class="row_label">In categories:</span>
      <span class="row_value">
        <a href="/index.php/en/books/arts/art-232">Art</a>,
        <a href="/index.php/en/books/major-collections/schopenhauer-359">
          Schopenhauer Collection</a>
      </span></div>
"""

BOOK_PAGE = (
    """
<html><head>
  <meta property="og:image"
    content="/components/com_djclassifieds/images/item/2833_cover.png" />
</head><body>
"""
    + BREADCRUMB
    + """
  <div class="title_top info"><h1>On the Comparative Place of Interest</h1>
    <span class="type_button">English</span></div>
  <div class="additional">
"""
    + CATEGORIES_ROW
    + """    <div class="row"><span class="row_label">Book ID:</span>
      <span class="row_value">2833</span></div>
  </div>
  <div class="general_det">
    <div class="profile_name_data"><h2>
      <a class="profile_name"
        href="/index.php/en/search-results/author/arthur-schopenhauer-358">Arthur
        Schopenhauer <span>(79</span> <span>books)</span></a>
    </h2></div>
    <div class="row_wikipedia">
      <a href="http://wikipedia.org/wiki/Arthur_Schopenhauer">wiki</a></div>
  </div>
  <div class="custom_det">
    <div class="row"><h3><span class="row_label">Year of first publication:</span>
      <span class="row_value">1851</span></h3></div>
    <div class="row"><h3><span class="row_label">Translator:</span>
      <span class="row_value">T. Bailey Saunders</span></h3></div>
    <div class="row"><h3><span class="row_label">License:</span>
      <span class="row_value">CC BY-SA 4.0</span></h3></div>
    <div class="row"><h3><span class="row_label">Edition:</span>
      <span class="row_value">A. L. Burt Company</span></h3></div>
  </div>
  <div class="additional attachments files-def"><h2>Book files</h2>
    <div class="row">
      <div class="row">
        <a href="https://onemorelibrary.com/index.php?view=download&amp;fid=14599">
        <span>On the Comparative - EPUB</span><br/>
        <span class="djc_filesize">epub | 9.72 KB | 440 hits</span></a></div>
      <div class="row">
        <a href="https://onemorelibrary.com/index.php?view=download&amp;fid=14598">
        <span>On the Comparative - PDF</span><br/>
        <span class="djc_filesize">pdf | 84.21 KB | 1226 hits</span></a></div>
      <div class="row">
        <a href="https://onemorelibrary.com/index.php?view=download&amp;fid=14600">
        <span>On the Comparative - MOBI</span><br/>
        <span class="djc_filesize">mobi | 20.47 KB | 352 hits</span></a></div>
    </div>
  </div>
  <img id="djc_mainimage"
    src="/components/com_djclassifieds/images/item/2833_main.png" />
</body></html>
"""
)


def _ref(**extra) -> WorkRef:
    return WorkRef(
        id="2833",
        source="onemorelibrary",
        extra={
            "title": "On the Comparative Place of Interest",
            "source_url": PAGE_URL,
            "category_id": "art-232",
            "category_name": "Art",
            "languages": ["en"],
            **extra,
        },
    )


def test_parse_book_page_extracts_metadata_and_download_links():
    work = parse_book_page(BOOK_PAGE, _ref(), PAGE_URL)

    assert work is not None
    assert work.id == "2833"
    assert work.title == "On the Comparative Place of Interest"
    assert work.languages == ["en"]
    assert work.license == "CC BY-SA 4.0"
    assert work.published == "1851"
    assert work.popularity == 1226 + 440 + 352
    assert work.source_url == PAGE_URL
    assert [book_format.name for book_format in work.formats] == ["epub", "pdf"]
    epub_url = work.formats[0].url
    assert epub_url is not None
    assert epub_url.endswith("fid=14599")
    assert work.formats[0].media_type == "application/epub+zip"
    assert work.extra["translator"] == "T. Bailey Saunders"
    assert work.extra["edition"] == "A. L. Burt Company"


def test_parse_book_page_maps_creator_and_broad_collection():
    work = parse_book_page(BOOK_PAGE, _ref(), PAGE_URL)

    assert work is not None
    (creator,) = work.creators
    assert creator.id == "358"
    assert creator.display_name == "Arthur Schopenhauer"
    assert creator.sort_name == "Schopenhauer"
    assert creator.extra["wikipedia_url"].endswith("Arthur_Schopenhauer")
    (collection,) = work.collections
    assert collection.id == "arts"
    assert collection.name == "Arts"
    assert collection.kind == "category"


def test_parse_book_page_skips_language_level_in_breadcrumb():
    page = BOOK_PAGE.replace(BREADCRUMB, LANGUAGE_BREADCRUMB)

    work = parse_book_page(page, _ref(), PAGE_URL)

    assert work is not None
    (collection,) = work.collections
    assert collection.id == "litterature-146"
    assert collection.name == "Littérature"


def test_parse_book_page_falls_back_to_first_listed_category_without_breadcrumb():
    page = BOOK_PAGE.replace(BREADCRUMB, "")

    work = parse_book_page(page, _ref(), PAGE_URL)

    assert work is not None
    (collection,) = work.collections
    assert collection.id == "art-232"
    assert collection.name == "Art"


def test_parse_book_page_falls_back_to_listing_category_without_page_categories():
    page = BOOK_PAGE.replace(BREADCRUMB, "").replace(CATEGORIES_ROW, "")

    work = parse_book_page(page, _ref(), PAGE_URL)

    assert work is not None
    (collection,) = work.collections
    assert collection.id == "art-232"
    assert collection.name == "Art"


def test_parse_book_page_uses_page_cover_and_falls_back_to_listing_category():
    work = parse_book_page(BOOK_PAGE, _ref(), PAGE_URL)

    assert work is not None
    assert work.cover is not None
    cover_url = work.cover.source_url
    assert cover_url is not None
    assert cover_url.endswith("2833_main.png")


def test_parse_book_page_returns_none_without_title():
    assert parse_book_page("<html><body><p>no book</p></body></html>", _ref()) is None


def test_fetch_reads_and_caches_pages(tmp_path):
    class Engine(DownloadEngine):
        def __init__(self):
            self.calls = 0

        def fetch_bytes(self, url, headers=None):
            del url, headers
            self.calls += 1
            return BOOK_PAGE.encode("utf-8")

    engine = Engine()
    metadata = OnemorelibraryMetadata(
        "https://onemorelibrary.com", engine=engine, cache_dir=tmp_path
    )

    first = list(metadata.fetch([_ref()]))
    second = list(metadata.fetch([_ref()]))

    assert [work.id for work in first] == [work.id for work in second] == ["2833"]
    assert engine.calls == 1
    assert (tmp_path / "onemorelibrary_metadata" / "2833.html").exists()


CURRENT_BOOK_PAGE = """
<html><head>
  <meta name="description" content="Download for free: On Beauty." />
  <script type="application/ld+json">
  {"@context": "https://schema.org", "@graph": [
    {"@type": "Book", "name": "On Beauty", "inLanguage": "en",
     "author": {"@type": "Person", "name": "Arthur Schopenhauer",
       "url": "https://onemorelibrary.com/index.php/en/search-results/author/arthur-schopenhauer-358",
       "sameAs": ["https://en.wikipedia.org/wiki/Arthur_Schopenhauer"]},
     "image": "https://onemorelibrary.com/components/com_djclassifieds/images/item/2833_thb.jpg",
     "genre": "Aesthetics", "bookEdition": "Digital edition",
     "translator": {"@type": "Person", "name": "T. Bailey Saunders"},
     "encoding": [
       {"@type": "MediaObject", "encodingFormat": "application/epub+zip",
        "contentUrl": "https://onemorelibrary.com/index.php?view=download&fid=14599"},
       {"@type": "MediaObject", "encodingFormat": "application/pdf",
        "contentUrl": "https://onemorelibrary.com/index.php?view=download&fid=14598"}
     ]},
    {"@type": "BreadcrumbList", "itemListElement": [
      {"@type": "ListItem", "position": 1, "name": "Books",
       "item": "https://onemorelibrary.com/index.php/en/books"},
      {"@type": "ListItem", "position": 2, "name": "English",
       "item": "https://onemorelibrary.com/index.php/en/languages/english"},
      {"@type": "ListItem", "position": 3, "name": "Arts",
       "item": "https://onemorelibrary.com/index.php/en/books/arts"},
      {"@type": "ListItem", "position": 4, "name": "Art",
       "item": "https://onemorelibrary.com/index.php/en/books/arts/art-232"},
      {"@type": "ListItem", "position": 5, "name": "On Beauty",
       "item": "https://onemorelibrary.com/index.php/en/books/arts/art-232/on-beauty-2833"}
    ]}
  ]}
  </script>
</head><body>
  <div class="ti1"><h1 class="t">On Beauty</h1></div>
  <section id="descargar" data-libro="2833" data-lengua="en">
    <a data-formato="epub" href="/index.php?view=download&fid=14599">EPUB</a>
    <a data-formato="pdf" href="/index.php?view=download&fid=14598">PDF</a>
  </section>
</body></html>
"""


def test_parse_book_page_supports_the_redesigned_site():
    page_url = (
        "https://onemorelibrary.com/index.php/en/books/arts/art-232/on-beauty-2833"
    )

    work = parse_book_page(CURRENT_BOOK_PAGE, _ref(), page_url)

    assert work is not None
    assert work.id == "2833"
    assert work.title == "On Beauty"
    assert work.languages == ["en"]
    assert work.source_url == page_url
    assert work.license == "Public domain"
    assert work.description == "Download for free: On Beauty."
    assert [book_format.name for book_format in work.formats] == ["epub", "pdf"]
    assert work.formats[0].url is not None
    assert work.formats[0].url.endswith("fid=14599")
    assert work.formats[0].media_type == "application/epub+zip"
    assert work.cover is not None
    assert work.cover.source_url is not None
    assert work.cover.source_url.endswith("2833_thb.jpg")
    assert work.extra["translator"] == "T. Bailey Saunders"
    assert work.extra["edition"] == "Digital edition"
    (creator,) = work.creators
    assert creator.id == "358"
    assert creator.display_name == "Arthur Schopenhauer"
    assert creator.sort_name == "Schopenhauer"
    assert creator.extra["wikipedia_url"].endswith("Arthur_Schopenhauer")
    (collection,) = work.collections
    assert collection.id == "arts"
    assert collection.name == "Arts"
    assert collection.kind == "category"


SPARSE_BOOK_PAGE = """
<html><head>
  <meta property="og:image" content="/components/cover.png" />
  <script type="application/ld+json">{not valid json</script>
  <script type="application/ld+json">{"@type": "WebPage", "name": "Ignore me"}</script>
  <script type="application/ld+json">"not a dict"</script>
  <script type="application/ld+json">
  {"@type": "Book", "name": "Sparse Book", "inLanguage": "English",
   "author": [],
   "encoding": [
     "not a dict",
     {"name": "missing format", "contentUrl": "https://example.org/x"},
     {"encodingFormat": 5, "contentUrl": "https://example.org/x"},
     {"encodingFormat": "application/x-mobipocket-ebook", "contentUrl": "x"},
     {"encodingFormat": "application/pdf"},
     {"encodingFormat": "application/pdf", "contentUrl": "https://onemorelibrary.com/dl?fid=1"},
     {"encodingFormat": "application/pdf", "contentUrl": "https://onemorelibrary.com/dl?fid=2"}
   ]}
  </script>
</head><body><h1>Sparse Book</h1></body></html>
"""


def test_parse_current_page_handles_sparse_metadata():
    ref = WorkRef(id="2833", source="onemorelibrary", extra={"source_url": PAGE_URL})

    work = parse_book_page(SPARSE_BOOK_PAGE, ref, PAGE_URL)

    assert work is not None
    assert work.title == "Sparse Book"
    assert work.languages == ["en"]
    assert work.creators == []
    assert work.collections == []
    assert work.description is None
    assert work.published is None
    assert work.popularity is None
    assert [book_format.name for book_format in work.formats] == ["pdf"]
    assert work.formats[0].url == "https://onemorelibrary.com/dl?fid=1"
    assert work.extra["translator"] is None
    assert work.extra["author_url"] is None
    assert work.cover is not None
    assert work.cover.source_url == "https://onemorelibrary.com/components/cover.png"


PLAIN_BOOK_PAGE = """
<html><head>
  <script type="application/ld+json">
  {"@type": "Book", "name": "Plain Book", "inLanguage": "Français",
   "datePublished": "1851",
   "author": [{"name": "Jane Austen (2 books)", "url": "/author/jane-austen/",
               "sameAs": ["https://example.org/jane"]}],
   "translator": "not a person object",
   "genre": "Aesthetics",
   "encoding": [
     {"encodingFormat": "application/epub+zip", "contentUrl": "/dl?fid=2"},
     {"encodingFormat": "application/epub+zip", "contentUrl": "/dl?fid=2"}
   ]}
  </script>
</head><body>
  <h1>Plain Book</h1>
  <div class="ti1"><p>In Français, translated by Someone</p></div>
</body></html>
"""


def test_parse_current_page_handles_plain_json_ld_and_fallbacks():
    ref = WorkRef(
        id="42",
        source="onemorelibrary",
        extra={
            "source_url": PAGE_URL,
            "description": "Listing description",
            "category_id": "art-232",
        },
    )

    work = parse_book_page(PLAIN_BOOK_PAGE, ref, PAGE_URL)

    assert work is not None
    assert work.id == "42"
    assert work.languages == ["fr"]
    assert work.published == "1851"
    assert work.description == "Listing description"
    assert work.extra["language_name"] == "Français"
    assert work.extra["translator"] is None
    assert work.extra["edition"] is None
    (creator,) = work.creators
    assert creator.id == "jane-austen"
    assert creator.display_name == "Jane Austen"
    assert creator.sort_name == "Austen"
    assert creator.extra["wikipedia_url"] is None
    assert creator.extra["author_url"] == "/author/jane-austen/"
    assert work.extra["author_url"] == "https://onemorelibrary.com/author/jane-austen/"
    (collection,) = work.collections
    assert collection.id == "art-232"
    assert collection.name == "art-232"
    assert work.cover is None


def test_parse_current_page_falls_back_to_sibling_language_and_skips_bad_breadcrumb():
    page = """
    <html><head>
      <script type="application/ld+json">
      {"@type": "Book", "name": "Fallback Book",
       "encoding": "not a list",
       "author": {"name": ""}}
      </script>
      <script type="application/ld+json">
      {"@type": "BreadcrumbList", "itemListElement": [
        "not a dict",
        {"name": "", "item": "https://onemorelibrary.com/index.php/en/books"},
        {"name": "Books", "item": "https://onemorelibrary.com/index.php/en/books"},
        {"name": "Other", "item": "https://example.org/elsewhere"},
        {"name": "Multi   space", "item": "https://onemorelibrary.com/index.php/en/books/arts"}
      ]}
      </script>
    </head><body>
      <h1>Fallback Book</h1>
      <div class="ti1"><p>In English, translated by Someone</p></div>
      <section id="descargar"></section>
    </body></html>
    """
    ref = WorkRef(
        id="7",
        source="onemorelibrary",
        extra={"source_url": PAGE_URL},
    )

    work = parse_book_page(page, ref, PAGE_URL)

    assert work is not None
    assert work.languages == ["en"]
    assert work.creators == []
    assert work.formats == []
    assert work.extra["language_name"] == "English"
    (collection,) = work.collections
    assert collection.id == "arts"
    assert collection.name == "Multi space"
