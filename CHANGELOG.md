# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html)
as of 2.0.0.

## [Unreleased]

### Fixed

- Downloader: honor `Retry-After` on 429/503 responses and share a per-host cooldown between all workers, so one rate-limited host (e.g. `open.umn.edu` for Open Textbook Library metadata) no longer lets every concurrent book exhaust its own retry budget and fail the whole run (#211)
- Progress reporting: distinguish attempted books from succeeded ones in the stats file and in the final "all books failed" error, which used to appear after a misleading 100% progress (#211)
- Stop setting the reserved ZIM `_category` tag for source labels that are not legacy reader categories: BNR, LJL, One More Library, Open Textbook Library and USAID DEC now use plain source tags, while Gutenberg and Wikisource keep their legacy categories (#218)
- Deduplicate ZIM image assets by content, replacing repeated images with aliases so OTL books sharing the same illustrations no longer produce hundreds of redundant-content warnings (#216)
- Open Textbook Library: skip empty and HTML error-page responses when mirroring online-edition assets, so image URLs that redirect to a web page no longer store HTML under an image path and introduce zimcheck internal and external link errors (#217)

## [1.3.0] - 2026-11-17

### Added

- Wikisource: add an HTML edition for the integrated reader, extracted from ws-export's `htmlz` export; the `xhtml` format the OPDS feeds still advertise is withdrawn upstream, so `--formats html` is served from `htmlz` instead (#11)

### Changed

- Add a shared OPDS layer (`core/opds.py` and `core/opds_source.py`) for feed parsing, self-contained `OpdsBook` mapping, metadata, format resolution, and per-work processing, then reuse it in the Bibliothèque numérique romande and Littérature jeunesse libre sources (#173)

### Fixed

- Open Textbook Library: remove the 300-page, 500-asset and 64 MiB truncation limits and mirror online editions in temporary disk storage; mirror scripts and images, preserve their MIME types, and fix dangling links and online-only dependencies (#206)
- `papers2zim-validate-i18n`: require every registered source to provide a locale namespace with `metadata_defaults.title` and `metadata_defaults.description`, catching a missing source namespace before it turns into a failed ZIM build (#202)
- Wikisource: download the editions ws-export serves instead of stopping with an error when a requested format is one it does not serve (`pdf`, so every run with the default `--formats all`), aligning with the other sources offering a restricted list of formats (#201)
- Zimfarm recipe schema: relax the BNR/LJL filter fields (`bnr_series`/`bnr_authors`/`bnr_categories`/`bnr_titles`, `ljl_series`/`ljl_authors`/`ljl_categories`/`ljl_titles`) from "exactly one must be set" to "at most one", which was wrongly rejecting every recipe that doesn't use the BNR/LJL sources, Gutenberg included (#199, [openzim/zimfarm#2106](https://github.com/openzim/zimfarm/issues/2106))

## [1.2.0] - 2026-11-13

### Added

- Add USAID DEC Archive source (`usaiddec`, alias `USAID`) for AidData's archive of USAID evaluation reports, with PDF downloads and catalog selection by Formatted Document ID (#165)
- `papers2zim-validate-i18n` now validates every locale's `metadata_defaults.title`/`description` against zimscraperlib's own `TitleMetadata`/`DescriptionMetadata` length rules, so an over-length translation is caught in CI instead of failing a ZIM build (#185)
- Add the `bibliothequenumeriqueromande` source (alias `BNR`) for scraping Bibliothèque numérique romande OPDS catalogue with EPUB downloads (#29)
- Add dedicated icons for BNR collections (#178)
- Add the `litteraturejeunesselibre` source (alias `LJL`) for scraping Littérature jeunesse libre OPDS catalogue with EPUB and PDF downloads and add icons for LJL collections (#39)

### Changed

- Wikisource: stop with an error listing the feeds when a language directory advertises more than one OPDS feed, instead of reading them all; add `--wikisource-feed` (Zimfarm recipe flag `wikisource_feed`) to choose which feed to read, and reject a response that is not an Atom feed (#13)
- Wikisource: use the real logo instead of the placeholder mark (#184)
- OneMoreLibrary, Open Textbook Library, USAID DEC and Bibliothèque numérique romande: use the real logos instead of the placeholder marks (#187)

### Fixed

- Gutenberg: rewrite every `<link rel="icon">` in a book's HTML head instead of only the first one, so books that repeat the cover tag (e.g. `77225`, which carries two identical ones) no longer ship a reference pointing outside the book's own folder — the case that made zimcheck fail on those ZIMs (#176)
- UI: hide the empty `#app` div when JavaScript is disabled, so the No-JavaScript fallback message appears at the top of the page instead of below the fold (#182)
- Gutenberg: shorten the Portuguese and Macedonian default ZIM titles, and the Open Textbook Library Dutch default description, which all exceeded openZIM's recommended metadata length and made the build fail (#185)
- Open Textbook Library: honor the `--languages` filter instead of ignoring it and always producing a full-catalog ZIM (#180)
- UI: escape special characters (e.g. `?`) in generated book file URLs instead of leaving them unescaped (#2)

## [1.1.0] - 2026-11-10

### Added

- Add author biographies and portraits from Wikipedia with `--with-author-details` (#31)
- Add support for sources without popularity: the source declares it, `config.json` carries the flag, and the UI hides flames and the most popular book and falls back to alphabetical sorting (#14)
- Wikisource: add the library mission to the about page (#18)
- Use book cover component with fallback images everywhere (#22)
- Hide the "Collections" navigation item and homepage shelves when the ZIM only has a single collection (#3)
- Revisit book grid for a better design and less rendering issues (#46)
- Wikisource: select books by page name with `--wikisource-pages`, stable across feed updates unlike `--books` positions (#73)
- Cache optimized EPUB and HTML images under an S3 bucket (`--optimization-cache`), keyed by the input image content so Project Gutenberg's frequent file rebuilds no longer defeat the cache (#32)
- One More Library: add the `onemorelibrary` source (aliases `OML`), scraping public-domain EPUB/PDF books with `--categories` and `--oml-ids` filters (#94)
- Show Creative Commons licenses as a localized name linking to the license, instead of the raw value of the source (e.g. a bare `http://creativecommons.org/licenses/by-sa/3.0` for Wikisource). The scraper reduces license URIs, short codes and names to an identifier (`licenseId` in the book JSON) shared by all sources (#17)
- UI: bring back the interface language switcher (`config.json` now carries the distinct book languages and a stable ZIM name). A ZIM built with a single language defaults its interface to that language instead of the browser's; a multi-language ZIM still defaults to the browser's. The switcher is a searchable, translate-icon-triggered list of native + English language names, with the browser and ZIM languages pinned first, and persists the choice per ZIM instead of globally (#35)
- UI: only offer a language in the interface switcher once its translation is at least 80% complete, counted per source (`common` + that source's own namespace) rather than combined across every source, so a barely-started translation isn't offered and adding a new source's untranslated strings can't silently drop an already-translated language from unrelated ZIMs (#113)
- UI: filter books, authors and collections by book language from a single control in the breadcrumbs bar, applied everywhere (books list, authors list, collections, home's popular/selected sections, author and collection detail pages). Author and collection previews now carry a per-language book count/popularity breakdown so filtered counts stay accurate without extra fetches (#101)
- Index the full text of each book in its search entry, from one format per book (HTML, then EPUB, then PDF), with `--index-format` to force one (#43)
- Wikisource: add book descriptions, sourced from each work's Wikidata item, since the ws-export OPDS feed carries none (#21)
- Add a proper per-source ZIM illustration and HTML favicon set: each source ships one SVG mark, rasterized at export time into the ZIM illustration metadata and a minimal favicon.svg/.ico, apple-touch-icon.png and web app manifest icon set, wired into both the Vue UI and the no-JS fallback pages with paths relative to the page so they resolve under kiwix-serve (#110)
- Add an info panel listing the explicit filters (collections, books, language, formats) used to build the ZIM (#4)

### Changed

- UI: when `--languages` is passed, the language filter is hidden if a single language was requested, and otherwise only lists the requested languages, even if some books also carry other languages (#148)
- Gutenberg: do not force HTML format when other formats are requested (#152)
- Gutenberg: scrape only the catalog entries typed `Text`. The dump also lists ~1250 audio recordings, images and datasets whose info page is all the mirror has; they used to be downloaded, fail in every format, and be dropped again with 1128 "could not be downloaded in any format" warnings in every run's log (#129)
- UI: upgrade to Vuetify 4, migrating to the Material Design 3 typography classes, grid alignment utility classes, and restoring the CSS reset the new version dropped (#26)
- UI: replace book grid borders with rounded card backgrounds, highlighted on hover, in book grid, book list, book carousel and author carousel (#61, #82)
- Gutenberg: replace `--with-author-details` with `--with-author-bio` and `--with-author-portrait` (#66)
- Author details: fetch biographies and portraits in the language the ZIM is built in, resolved through Wikipedia's interlanguage links, and keep the English picture when the localized article has none (#65, #84)
- Gutenberg: prefer the cover declared by the downloaded EPUB over Project Gutenberg's ~200px `cover.medium.jpg` thumbnail, which yields sharper covers without an extra download; the thumbnail stays as fallback (#68)
- Fine tune UI display (margins, ...) (#85)
- UI: blur background content behind ZimInfoDialog (#87)
- Rename the ambiguous `Creator.name`/`first_name`/`last_name` to `display_name` (the formatted string shown to readers) and `sort_name` (the last name alone, used only to sort, never displayed), dropping the unused decomposed first/last name fields; the JSON/UI `name` field is now `displayName` (#64)
- UI: when the application fails to start, explain that reloading is unlikely to help and point to the more limited No-JavaScript interface instead (#119)
- One More Library and Open Textbook Library: emit one broad collection per book instead of hundreds of leaf categories. OML uses the category above the book's own, OTL resolves every subject to its root through the published subject tree because textbook records often omit the ancestors; document the collection policy, give both sources dedicated category icons, and drop the OTL subject translations that no longer correspond to an emitted collection (#117)
- UI: stop loading the whole books catalog to display a page of it. `books.json` is now a manifest carrying `bookCountByLanguage`, and the catalog is chunked into `books-pages/{sort}/{n}.json` — one page set per sort criterion the UI offers (`popularity`, `title`, `author`), each cut in the direction the UI sorts it by default, which is the only direction its sort control offers. The books list, home's selected books and the collections sidebar total render from the pages they actually show, fetch the next one as the reader scrolls, and switch directory with a spinner when the reader sorts; a language filter is applied to the pages as they arrive, so no view merges the catalog any more and only the page set being browsed stays in memory (#140)
- Slim `BookPreview`'s embedded author and description down to a minimal reference and short excerpt, cutting `books.json`/`collections/*.json`/`authors/*.json` bloat (#138)
- Gutenberg: merge History LCC shelves C, D, E and F into a single shelf, and stop splitting the Language and literature shelf by sub-class for single-language ZIMs (#47)

### Fixed

- HTML reader: isolate reader buttons from book stylesheets (#164)
- UI: fix the EPUB reader failing to open in kiwix-android, kiwix-desktop and kiwix-apple, which hand `blob:` iframe navigations (how `foliate-js` renders each section) off to an external app instead of letting the in-page viewer handle them; patch `foliate-js` to write section content into the iframe's document directly instead of navigating it (#169)
- UI: fix contrast in the EPUB reader table of contents pane in light mode (#158)
- UI: fix asymmetric left and right margins of the books grid in collections view on mobile (#156)
- UI: implement progressive loading with infinite scroll in author and collection book carousels (#155)
- Fix the HTML reader's book-information icon showing an exclamation mark instead of an "i" (#147)
- UI: cap the book-language filter dropdown's height with a scrollbar instead of letting it grow unbounded, and add the same type-to-filter search box the interface-language switcher already had (#145)
- Gutenberg: stop a corrupted book file (an HTML error page served with a 200 status, a truncated transfer) from dropping the whole book. Downloaded EPUB/PDF content is validated before it is stored, an unreadable EPUB costs its format instead of the book, and a readable EPUB that cannot be optimized is kept unoptimized instead of re-raising into the pipeline's generic handler (#135)
- UI: fix breadcrumbs always ellipsizing the second item regardless of available space, and let every item (including the current page's, which can be an arbitrarily long book title or author name) ellipsize instead of overflowing when space is tight, on both desktop and mobile (#143)
- Keep the original extension when appending `.webp` to converted image output filenames, so two source images sharing a basename but differing only in extension (e.g. `001.jpg` and `001.png`) no longer collide on the same ZIM path and silently drop one of the two (#133)
- UI: make the empty state message readable in both themes by using the normal text color inside the tinted alert, rounding its corners, and switching the `info` accent to the existing palette blues (the dark theme also gets its own info/error/success/warning colors instead of reusing the light ones) (#123)
- Wikisource: ignore non-image metadata covers in EPUBs and use declared-only covers so books without a cover fall back to the placeholder instead of extracting the site logo (#16)
- Remove leftover `common` translation keys (`uiLanguage`, `chooseLanguage`, `anyCatalog`, `search`, `mainLanguages`, `otherLanguages`, `navigateTo`, `sortBy`) from removed features, which were counting against every translator's completion percentage for no reason (#112)
- UI: switch layout disposition to RTL when an RTL language is selected, and convert physical margins/paddings to logical properties (#86)
- Resolve ZIM language metadata for ISO 639-3 codes with no ISO 639-1 equivalent (e.g. `grc`/Ancient Greek) without having to hardcode each one, and fix `fur`/Friulian being mislabeled as the unrelated `fvr`/Fur language (#102)
- Gutenberg: stop failing to build the `mul` ZIM when any book carries an unmappable language code (`myn`, `nai`); such codes are now dropped from ZIM language metadata, with a warning logged, instead of blocking the whole build (#121)
- Gutenberg: stop rejecting the whole HTML zip for books that bundle images, stylesheets or audio under a subfolder other than `images/` (e.g. `music/`, `style/`+`img/`); any subfolder layout is now extracted under the book's own ZIM folder, with every reference to it rewritten accordingly, instead of only `images/` being allowed and the rest silently falling back to a worse format (#131)
- Fix the "see all" arrow in popular-collections and section headers pointing the wrong way in RTL languages (#107)
- Fix the space before a shelf's book count being included in its link underline (#24)

- Promote Wikisource `issued` to standard `published` metadata (#10)
- Wikisource: stop offering the withdrawn `xhtml` format, and fail early when a requested format is not offered by ws-export (#11)
- Wikisource: stop offering the `mobi` format, which could never be requested or downloaded (#12)
- About page: render the introduction and mission paragraphs a source declares, instead of a fixed number, so a source with no mission no longer prints raw translation keys (#18, #19)
- Fix UI browser language detection: use all preferred browser languages and stop persisting the auto-detected language (#50)
- UI: sort collections alphabetically by display name in sidebar (#48)
- Gutenberg: prefer the bundled cover asset over a `<link rel="icon">` href, which PG sometimes mistags with an unrelated illustration (#49)
- Open Textbook Library: trust the container's system CA store, which includes the `emSign ECC Root CA - G3` issuer of open.umn.edu that `certifi` does not ship, and re-enable the OTL integration tests (#83)
- Gutenberg: stop scrambling author names with a free-text suffix (e.g. "active 1799-1828"), displaying it in parentheses after the name instead of folding it into the first name (#64)
- Gutenberg: place a recognized title before the name ("Sir Thomas Browne", "Lady Frances Balfour") and a generational suffix after it ("Horatio Alger Jr.") instead of in parentheses; any other suffix (dates, "Saint", other titles, ...) still defaults to parentheses (#64)
- Stop mentioning the author twice in a book's full-text search index entry when the book has no description (#64)
- Wikisource: drop the `base_url` and `engine` state the metadata port never used, and let each source declare its metadata constructor kwargs through `metadata_options` (#9)
- UI: use readable slugs in user-visible locations instead of source ids (`#/book/bleak-house` in the address bar, author and collection search entries and No-JavaScript pages). One shared `slugify()` keeps letters and digits of every script, so non-Latin titles stay readable, and an export-time pass makes the slugs unique per namespace with `-1`, `-2` suffixes for duplicates. Items written while downloading — mirrored editions and book search entries — cannot know their slug yet and link to the UI by source id, so the book detail stays addressable that way through a ZIM alias of the slug file (#114)
- Gutenberg: skip a book whose RDF is missing from the mirror instead of logging it as a fatal error (#134)

## [1.0.0] - 2026-09-25

- initial version of `papers` scraper, successor of `gutenberg` scraper with support for multiple sources and a brand new Vue.JS UI
