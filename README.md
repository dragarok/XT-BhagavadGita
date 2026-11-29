# Sanskrit Library for the Xteink X4 Pro

An Ink App for the X4 Pro's firmware, XT Licorice (API 2.18): Sanskrit books to read and learn
from, word by word, all on the reader. It never uses Wi-Fi.

| Book | Text, translation, notes | Verses |
|---|---|---|
| The Bhagavad Gita | Annie Besant (1922): translation and footnotes | 701 verses in 18 chapters |
| The Yoga Sutras of Patanjali | Swami Vivekananda, *Raja-Yoga* (1896): translation and commentary | 195 sutras in 4 padas |
| The Ashtavakra Gita | John Richards (1994): translation | 298 verses in 20 chapters |
| The Isha Upanishad | Robert Ernest Hume (1921): translation, headings and notes | 18 verses |
| The Katha Upanishad | Hume | 119 verses in 6 vallis |
| The Mundaka Upanishad | Hume | 64 verses in 6 khandas (1.1 to 3.2) |
| The Mandukya Upanishad | Hume | 12 sections |
| The Shvetashvatara Upanishad | Hume | 113 verses in 6 chapters |

Every book is read the same way: the Sanskrit, its padachheda with a meaning under every word, a
page per word with its grammar, then the translation. More books are added one at a time (see
[Adding a book](#adding-a-book)).

**Download:** `bhagavadgita.xtapp` from the [latest release](https://github.com/dragarok/XT-BhagavadGita/releases/latest).

## What it does

- **Library:** the books, four to a page, each with how far it was read. Continue opens the last
  verse read, in the last book read.
- **Verse:** the shloka (or sutra) in Devanagari, then its padachheda (the verse with sandhi
  undone, compound members joined by hyphens) with a short English meaning under every word, then
  the English translation, then the notes: Besant's footnotes, Vivekananda's commentary or Hume's
  notes. In the Upanishads the line above the translation is Hume's heading for the passage, or
  who speaks.
- **Word meanings:**
  - Grammar shapes each meaning: न जातु नासम् reads "not ever not I was", फलेषु "in fruits",
    अर्जुन "O Arjuna", मोक्षयिष्यामि "I will liberate".
  - In the Yoga Sutras the technical words keep their sense: चित्त-वृत्ति-निरोधः reads
    "mind-modification-restraint", परम् (1.16) "higher", अतीत-अनागतम् (4.12) "past and future".
  - In the Ashtavakra Gita the long compounds read whole: धर्म-अधर्मौ (1.6) "right and wrong",
    अहम्मान-महा-कृष्ण-अहि-दंशितः (1.8) "bitten by the great black snake of ego", and its teaching
    words keep their sense (बोधः "awareness", साक्षी "witness", विश्वम् "universe").
  - In the Upanishads the words read as Hume reads them: ईशा (Isha 1) "by the Lord", अमृतम्
    "immortal", वरः "boon", यम "O Yama"; द्वा सुपर्णा सयुजा सखाया (Mundaka 3.1.1) "two birds united
    friends"; प्रज्ञान-घनः (Mandukya 5) "a mass of cognition".
  - They come from `tools/glossary.tsv`, which covers 80% of the Gita's words, and from
    `tools/glossary_ys.tsv`, `tools/glossary_av.tsv` and `tools/glossary_up.tsv` on top of it for
    the other books. Any line there can be edited. The rest use the corpus's sense or its first
    dictionary meaning.
- **Padachheda on or off:** the middle button of the verse screen, or Settings. Off shows only the
  shloka and the translation.
- **Long verses** take two pages, and a sutra with its commentary several. The translation is
  kept on one page.
- **Long press any word**, in the verse or in its padachheda. The word's page opens with
  the words it is made of. Each word comes with its base form, its grammar ("noun, masculine nominative
  plural", "verb: imperfect 1st person singular", "first part of a compound") and its meaning.
  - < Word and Word > step through the verse word by word.
  - A long word, such as 2.2's अनार्यजुष्टमस्वर्ग्यमकीर्तिकरमर्जुन, takes two pages.
- **Moving around:**
  - A book's home lists its chapters (the Gita's 18, the Yoga Sutras' 4 padas, the Ashtavakra
    Gita's 20, each by who speaks and its first words; an Upanishad's by Hume's heading). A chapter
    shows its Devanagari name and a grid of its verses (up to the Ashtavakra Gita's 100 in
    chapter 18). The Isha and the Mandukya are one chapter each, and a verse is cited by its number
    alone (Isha 17); a Mundaka verse by mundaka, khanda and verse (Mundaka 2.2.7).
  - Next and Prev (also the side keys and swipes) go through the pages of a verse, then on to
    the next verse, across chapters, to the end of the book; on the library, through its pages.
  - Back goes up one level: word, verse, chapter, book, library. Back on the library leaves the
    app.
  - Each book remembers its last verse.
- **Settings** (for every book): padachheda and meanings, translation, notes and commentary,
  English text size and Devanagari size (small, medium or large each), and About and sources.

## Install

1. Copy `bhagavadgita.xtapp` (about 2.9 MB, from the
   [latest release](https://github.com/dragarok/XT-BhagavadGita/releases/latest)) to the root of
   the SD card.
2. Copy `TiroDevanagariHindi-Regular.ttf`
   ([Google Fonts](https://fonts.google.com/specimen/Tiro+Devanagari+Hindi)) into the card's
   `Pushed Fonts` folder, and pick it in Ink App settings. The app's Devanagari is drawn in that
   font. A `.ttf` without Devanagari shows no Sanskrit.
3. On the reader, open All Files, tap `bhagavadgita.xtapp`, then Install.
4. Open it from ≡ → Ink App. It is listed as Sanskrit Library (before 0.4.0: Bhagavad Gita). It
   installs over the Gita app and keeps its settings and last verse.
5. The first time a book is opened, the app puts it into its storage folder on the card, behind a
   progress screen with Cancel. This is done once per book (and again only when an update changes
   the book). From the reader's package speed, that is about 20 s for the Gita and a few seconds
   for an Upanishad (Katha and Shvetashvatara 275 KB, Isha 45 KB). About and sources shows, for
   each book, how long it took on this reader.

## Speed: one book at a time, from storage

The package is read slowly deep into a file: the reader decrypts a package file from the top, so
0.2's 900 KB file took 15 s to reach its end. Files in the app's storage folder
(`XTApps/bhagavadgita/files/` on the card) are read whole and fast. So since 0.6.0:
- the package holds the list of books, the About text and one bundle per book (`pack-<id>.txt`).
  The reader cannot open a package file over 1 MB (it fails with "out_of_memory"), so a bundle over
  512 KB comes in parts (the Gita's: `pack-bg-1.txt` to `pack-bg-3.txt`), each starting at one of
  the book's files, read in turn. `kit/xtpack.py` refuses a data file over 1 MB, and the tests'
  package stub refuses to open one, as the reader does;
- a book's bundle is unpacked into storage the first time the book is opened, a part at each tick
  (48 KB or 450 ms, whichever comes first), so the reader stays responsive and Cancel works;
- after that, the book is read only from storage, and only the book that is open: a verse reads one
  file of about 24 KB (the 16 or so verses around it, so the next verse is usually already read),
  and a word's page reads its dictionary entries from files of 16 KB;
- a bundle's stamp (a hash) is kept with the book in storage; when an update changes the book, it
  is unpacked again and the files the old version had and the new one has not are removed;
- adding books costs nothing to the books already there: the library reads one 2 KB list, and each
  book's files are its own.

The rest is as before:
- reading and laying out a verse happen when it is opened, not while drawing;
- the slow steps ask the reader for more time (`ctx.budget:extend`).

## Devanagari: the reader's own font

The reader draws Devanagari correctly when its `.ttf` has it: with Tiro Devanagari Hindi, conjuncts
join and the i-sign goes before its consonant, in books and in Ink Apps alike. So since 0.3.0 the
Sanskrit is plain UTF-8 text, and the app lays out every word itself. That's how it knows each
word's place for the long press, and how it centres the meaning under each word.

Versions 0.1 and 0.2 drew the Devanagari as 1-bit pictures made on the Mac. They were 8-9 MB, and
some verses took up to 15 s to open.

The `.bin` fonts can't do Devanagari: a `.bin` holds one bitmap per code point, so letters
never join.

## Sources and licences

| What | Source | Licence |
|---|---|---|
| Gita: Sanskrit text, translation, notes | Annie Besant, *The Bhagavad-Gita*, 4th ed. (1922), as proofread on English Wikisource | public domain |
| Yoga Sutras: Sanskrit text, translation, commentary | Swami Vivekananda, *Raja-Yoga* (1896), "Patanjali's Yoga Aphorisms", *The Complete Works*, vol. 1, as proofread on English Wikisource | public domain |
| Ashtavakra Gita: translation | John Richards (1994), as on English Wikisource ("Ashtavakra Gita") | dedicated by him to the public domain |
| Ashtavakra Gita: Sanskrit text | the DCS (below), which has the whole text verse by verse; checked against Sanskrit Wikisource (अष्टावक्रगीता) | CC BY 4.0 |
| Upanishads: translation, headings, notes | Robert Ernest Hume, *The Thirteen Principal Upanishads* (Oxford, 1921), transcribed from the Internet Archive scans into `tools/hume_up.txt` | public domain |
| Upanishads: Sanskrit text | Sanskrit Wikisource (ईशोपनिषत्, कठोपनिषत्, मुण्डकोपनिषद्, माण्डुक्योपनिषत्, श्वेताश्वतरोपनिषत्), with its typos put right | public domain (Wikisource's pages: CC BY-SA 4.0) |
| Padachheda, base forms, grammar, meanings | Oliver Hellwig: Digital Corpus of Sanskrit (DCS). 2010-2024 (GitHub `OliverHellwig/sanskrit`) | CC BY 4.0 |
| Devanagari typeface (the reader's `.ttf`, not in the package) | Tiro Devanagari Hindi, Tiro Typeworks, from `google/fonts` | SIL OFL 1.1 |
| The app, its tools, `tools/glossary*.tsv`, `tools/ys_words.txt`, `tools/av_words.txt`, `tools/up_words.txt` and `tools/up_fixes.txt` | this repository | MIT (`LICENSE`) |
| The build kit in `kit/` | see [`kit/README.md`](kit/README.md) | MIT |

The data files in `data/` and `sources/*.json` are derived from the DCS, so they stay under
CC BY 4.0: credit the DCS as above when you reuse them.

Chapter 13 follows Besant's numbering: 35 verses, with Arjuna's question as verse 1. Editions that
leave that verse out have 34.

The Yoga Sutras follow Vivekananda's numbering: 51, 55, 56 and 33 sutras. He counts 3.22 (some
editions don't), and gives the disputed 4.16 only in a note, so his 4.16-4.33 are 4.17-4.34 in
most editions.

The Ashtavakra Gita has 298 verses in 20 chapters (20, 25, 14, 6, 4, 4, 5, 4, 8, 8, 8, 8, 7, 4,
20, 11, 20, 100, 8, 14), in the DCS and in Richards alike. A speaker's line (जनक उवाच, अष्टावक्र
उवाच) is shown with the verse it introduces, as Richards does. The book has no chapter titles, so
the app lists a chapter by its speaker and the first words of its translation, and gives its
Devanagari name as प्रथमं प्रकरणम् and so on.

The Upanishads follow Hume's numbering, which is the usual one:
- Katha: six vallis, numbered 1 to 6 as Hume numbers them (editions that count two adhyayas of
  three vallis call 4 to 6 2.1 to 2.3).
- Mundaka: six khandas, cited by mundaka, khanda and verse. Wikisource prints 2.2.7 as two
  verses; it is one here.
- Where the editions read differently (Shvetashvatara 1.7, 2.6, 3.17, 6.16), the Sanskrit is the
  reading Hume translates.

The translations on heritage.iitk.ac.in/SBG (Gambhirananda, Adidevananda, Sankaranarayan, and
the commentary translations) aren't included. That site's licence (HCAL 1.2) forbids copying
them by automated means. Public-domain commentaries are planned instead: Shankara's in Alladi
Mahadeva Sastri's translation (1897) and Ramanuja's in A. Govindacharya's (1898).

## Build

```sh
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt     # once

.venv/bin/python -I kit/lualint55.py src/*.lua
.venv/bin/python -I test_gita.py                       # bundles src/ into index.lua, then tests
.venv/bin/python -I kit/xtpack.py . -o dist/bhagavadgita.xtapp
```

- Edit `src/main.lua`, never `index.lua`: `bundle.py` makes it from `kit/gamekit.lua` and `src/`.
  It is committed, because it is what the package carries.
- `data/` and `sources/*.json` are committed too, so building needs no download. To make them
  again from the sources:

  ```sh
  .venv/bin/python -I tools/fetch_sources.py    # Wikisource, DCS, the font -> sources/cache/ (not committed)
  .venv/bin/python -I tools/build_data.py       # -> sources/gita.json
  .venv/bin/python -I tools/build_ys.py         # -> sources/ys.json
  .venv/bin/python -I tools/build_av.py         # -> sources/av.json
  .venv/bin/python -I tools/build_up.py         # -> sources/up_<book>.json (the five Upanishads)
  .venv/bin/python -I tools/write_data.py       # -> data/ (the library, About, a bundle per book)
  .venv/bin/python -I make_icon.py              # -> icon.png
  ```

- `tools/gloss.py` makes the meanings: the base meaning from `glossary.tsv`, then English for the
  grammar:
  - nouns get a plural and a case word (with, for, from, of, in, O);
  - pronouns become I / me / my / in me;
  - verbs get person and tense (I was, we will be, is said, fight!, let it be);
  - participles become seen / seeing / having seen / to be seen.
  After editing the glossary, run `write_data.py` again.
- `build_data.py` aligns Besant's printed words with the DCS analysis: both texts go to SLP1
  and are matched letter by letter, which agrees on 98-100% of letters in every chapter.
  - 26 of the 6554 printed words have no analysis.
  - 43 more borrow theirs from another place where the same word is printed.
- `build_ys.py` does the same for the Yoga Sutras, sutra by sutra. The DCS leaves some sutras
  out (3.3-3.13, 4.20-4.23 among them), analyses others only in part, and gives a few wrong forms
  (i-stem ablatives as -yāḥ, pathī for panthāḥ). Those 68 sutras are analysed in
  `tools/ys_words.txt`, in the corpus's own terms (lemma, part of speech, features), and the
  analysis there wins. All 512 printed words have their words. `build_ys.py --todo` lists any
  sutra that still needs one.
- `build_av.py` builds the Ashtavakra Gita from the DCS alone: the corpus's text is the printed
  text, so the words align exactly. The Devanagari joins a word to the next where the printed
  text would (before a vowel, or after a final r). Eight verses where the corpus has a typo
  (2.5 tanmatram, 19.5 turiyaṃ), drops a visarga (4.3), cuts a compound in two (18.3) or leaves
  words out are analysed in `tools/av_words.txt`. All 3187 printed words have their words.
- `build_up.py` builds the Upanishads: the Sanskrit Wikisource text, Hume's translation from
  `tools/hume_up.txt`, and the words:
  - Katha, Mundaka and Shvetashvatara are in the DCS. Its text is unsandhied and its sentences
    run across verses, so its words are matched to the printed words one by one (SLP1, letter by
    letter). Words it leaves out, gives without a form, or analyses for another reading are in
    `tools/up_fixes.txt`, per printed word. Typos in the Wikisource text (प्रणो for प्राणो, तेने
    for तेन) are put right in `CORRECT`. All 3574 printed words have their words.
  - The DCS has no Isha or Mandukya: both are analysed in `tools/up_words.txt`, line by line in
    the corpus's terms, and printed from that analysis with sandhi joining the words as the
    editions print them (यस्तु, जिजीविषेच्छतं).
  - `build_up.py --todo` lists any verse that still needs a word.
- `build_data.py` also puts right what the corpus gets wrong in every book: ḷ written as a
  halfwidth sign, vocatives undone as -aiḥ (तातैः for तात), तत्/चेत् given as tad/ced in the
  padachheda, and त्वम् ("you") given as the suffix -tva.

**`test_gita.py`** runs the app under Lua 5.4 against the packed data. The stubs act like the
device: seek on package files, storage with the reader's limits (plain names, 40 KB writes, 512
files), ticks, method calls only, a clear at the start of every frame, text at whole pixels. It
checks that:
- a book opened for the first time goes into storage behind a progress screen, which Cancel
  stops; a full card shows why and lets Back out; a changed book is unpacked again and its stale
  files removed, even when seek fails;
- every verse of every book opens from storage alone (never the package), with its first and last
  word pages, reading at most one verse file (24 KB), and few reads in all (105 for 1520 verses);
- every word of every book but the Gita has its analysis, grammar and a meaning, and a word's page
  reads at most 35 KB;
- a long press on any word, or on its meaning, opens that word;
- Back leaves the app only from the library, on the release of a press made there (the reader
  leaves when the app passes a release on);
- no screen goes over the draw-command budget;
- a button label too long for its button gets a shorter form ("Ashtavakra 18.100", "Read
  18.100"), never a cut one;
- settings and each book's last verse survive a restart, and 0.3's settings are read on.

## Data format

See the docstring of `tools/write_data.py`. In short:
- `data/books.txt` has a line per book: titles, the words for its parts (Chapter, Pada, Valli,
  Part; verse, sutra, section), how many chapters and verses, chapter labels (Mundaka:
  1.1,1.2,2.1,...), its bundle's parts (comma-separated), the bundle's stamp and size.
- `data/about.txt` is the About text, read when About opens.
- `data/pack-<id>.txt` is a book's bundle: each of its files as a line `\x01name\tlines`, then its
  lines. A bundle over 512 KB is cut into `pack-<id>-1.txt`, `pack-<id>-2.txt`, ..., between two of
  its files. Unpacked into storage, a book is:
  - `<id>-head.txt`: its chapters (number, verses, title, Devanagari name), and the first verse of
    each verse file and the first entry of each lexicon file;
  - `<id>-vNN.txt`: verses, about 24 KB a file, byte offsets on the first line. A verse is one `V`
    line (the texts, and the shloka as lines of words and punctuation), then one `T` line per
    printed word (its padas with their meanings, and its words for the word page, whose grammar
    and dictionary entry are numbers);
  - `<id>-g.txt`: the grammar labels (line k is label k);
  - `<id>-xNN.txt`: the dictionary entries (base form and meaning), about 16 KB a file, byte
    offsets on the first line;
  - `<id>-ok.txt`: the stamp of the bundle it came from.

## Adding a book

1. A build script writes `sources/<book>.json` in `gita.json`'s shape: chapters of verses, each
   verse with its printed lines, every printed word with its padas and its DCS-style words.
   `build_ys.py` is the model when the text and translation come from one book, `build_av.py`
   when the DCS has the whole text, `build_up.py` when the text, the translation and the words
   come from three places: a public-domain translation, the DCS where it has the text, hand
   analyses where it doesn't.
2. A glossary of the book's own senses, `tools/glossary_<book>.tsv`, if its words differ from the
   Gita's (`lemma`, `lemma:form` for one form, `a+b+c` for a whole compound).
3. An entry in `BOOKS` in `tools/write_data.py`: titles, the words for its parts, chapter labels
   if they are not 1, 2, 3, its sources for About.
4. `write_data.py`, then the tests. The app needs no change: it reads the library from
   `books.txt`, and a new book is one more bundle. The package holds a handful of files however
   many books it has (xtpack takes 128), and a book's size only sets how long its first opening
   takes.

## Releases

`.github/workflows/release.yml` lints, tests and packs the app on every push and pull request.
On `main`, if `manifest.json` has a version with no release yet, it creates the release
`v<version>` with `bhagavadgita.xtapp` attached. Bumping `"version"` in `manifest.json` is all a
release takes.

## Layout

| Path | What |
|---|---|
| `manifest.json`, `icon.png`, `index.lua`, `data/` | the app as packed |
| `src/main.lua` | the app's source |
| `tools/` | fetch the sources, align them, make the glosses and the data files |
| `sources/gita.json`, `sources/ys.json`, `sources/av.json`, `sources/up_*.json` | the aligned texts: each verse with the analysis of every word |
| `test_gita.py` | the offline tests |
| `kit/` | the vendored build kit: packer, bundler, test harness, Lua 5.5 lint |
