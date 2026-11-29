"""Write the app's data files (data/) from the books' sources/*.json: plain text, no pictures.

    python -I tools/write_data.py      # after build_data.py (the Gita) and build_ys.py (the Yoga Sutras)

The reader draws Devanagari itself with the .ttf picked in Ink App settings (Tiro Devanagari Hindi,
checked on the device: conjuncts and vowel signs come out right), so the Devanagari goes in as
UTF-8 text and the app lays it out.

BOOKS below is the library, in the order the app lists it. A new book is a build script that
writes sources/<book>.json in gita.json's shape, plus an entry here.

Every book is its own set of files, and the app reads only the book that is open. The package
(data/) carries the list of books and one bundle per book; the first time a book is opened, the
app unpacks its bundle into its storage folder on the SD card (XTApps/<app id>/files/), and from
then on reads the book from there. Storage files are read whole and fast (the Dictionary app reads
200 KB shards instantly), unlike package files, which the reader decrypts from the top (0.2's
900 KB file took 15 s to reach its end). So a book is cut into files of about 24 KB, each read in
one go, and the package keeps a handful of files however many books it holds (xtpack takes 128).
The reader refuses to open a package file over 1 MB ("out_of_memory", see kit/xtapp.py), so a
bundle over PART_MAX is cut into parts, between two of its files.

data/books.txt      the library, a line per book:
                    B<TAB>id<TAB>title<TAB>Devanagari title<TAB>short title<TAB>tag<TAB>chapter word
                      <TAB>verse word<TAB>verses word<TAB>subtitle<TAB>notes kind (notes | commentary)
                      <TAB>chapters<TAB>verses<TAB>chapter labels<TAB>bundle parts<TAB>stamp<TAB>bundle bytes
                    chapter labels: empty (chapters 1, 2, ...), "-" (one chapter: a verse is cited by
                    its number alone), or a label per chapter, comma-separated (Mundaka: 1.1,1.2,2.1,...)
data/about.txt      A<TAB>id<TAB>paragraph: the About text (id * for all books); read when About opens
data/pack-<id>.txt  the book's bundle: each of its files as a line "\x01name\tlines" and then its lines.
                    A bundle over PART_MAX is cut into parts, pack-<id>-1.txt, pack-<id>-2.txt, ...,
                    each starting at one of its files; books.txt lists the parts, comma-separated, and
                    the app reads them in turn. The stamp in books.txt (a hash of the bundle) is
                    written to <id>-ok.txt when the bundle is unpacked; when it differs (a new version
                    of the book), it is unpacked again.

A book's files (in its bundle, then in storage):
<id>-head.txt       C<TAB>n<TAB>verses<TAB>title<TAB>Devanagari name     (a chapter)
                    F<TAB>the first verse of each verse file (verses counted from 0 through the book)
                    X<TAB>the first entry of each lexicon file
<id>-g.txt          the grammar labels ("noun, masculine nominative singular"): line k is label k; a
                    word gives its grammar as k
<id>-xNN.txt        the lexicon: the first line is the byte offsets of the file's entries; an entry is
                    "k\tbase form (Devanagari, empty when it is the word itself)\x1fdictionary meaning";
                    a word gives its entry as k
<id>-vNN.txt        the verses: the first line is the byte offsets of the file's verses; then
                    a verse is one V line, then one T line per printed word:
  V<TAB>book<TAB>ref<TAB>speaker<TAB>english<TAB>notes<TAB>shloka<TAB>n
    notes separated by \\x1f (Besant's footnotes, or Vivekananda's commentary, a paragraph each);
    shloka = lines separated by \\x1e, a line = items separated by \\x1f, an item is a printed
    word, or punctuation marked with a leading ~ (। or ॥ १२ ॥)
  T<TAB>printed word<TAB>padas<TAB>words
    padas: pada\\x1fgloss, separated by \\x1e (the padachheda of this word, with the short meaning)
    words: word\\x1fgrammar k\\x1fsense\\x1flexicon k, separated by \\x1e (the word page)
English is folded to the letters the reader's system font has (Krishna, Ârya), as Besant writes it.
"""
import hashlib, json, os, re, sys

HERE = os.path.dirname(os.path.abspath(__file__))
APP = os.path.dirname(HERE)
SOURCES = os.path.join(APP, 'sources')
DATA = os.path.join(APP, 'data')
sys.path.insert(0, HERE)
import gloss  # noqa: E402
from gloss import pada_gloss  # noqa: E402

VERSE_FILE = 24_000         # a verse file holds verses up to this many bytes (the app reads it whole)
LEX_FILE = 16_000           # and a lexicon file entries up to this many
FILE_MAX = 40_000           # the largest file storage:write was checked with on the reader
PART_MAX = 512 * 1024       # a bundle part at most: the reader cannot open a package file over 1 MB
SMALL = {'of', 'the', 'and', 'by', 'from', 'between', 'a', 'to', 'in'}
MEAN_MAX = 160               # dictionary meanings on the word page are cut here

ABOUT = [
    'The short meaning under each word is a gloss made for this app from the word analysis. '
    'Long press a word for its full grammar and dictionary meanings.',
    'Devanagari: drawn by the reader with the .ttf picked in Ink App settings (Tiro Devanagari Hindi, '
    'SIL Open Font License).',
    'Everything is on the reader: no Wi-Fi is used.',
]
HUME = ('Translation, topic headings and notes: Robert Ernest Hume, The Thirteen Principal Upanishads (1921), '
        'public domain, transcribed for this app from the Internet Archive scans. The line above a translation '
        "is Hume's heading for the passage, or who speaks.")
WIKISOURCE = ('Sanskrit text: Sanskrit Wikisource, with its typos put right against the Digital Corpus of Sanskrit '
              'and the printed editions.')
DCS_UP = ('Padachheda, grammar and meanings: the Digital Corpus of Sanskrit (DCS), Oliver Hellwig 2010-2024, '
          'CC BY 4.0. Words the corpus leaves out or analyses for another reading were analysed for this app '
          'in its terms.')
HAND = ('The Digital Corpus of Sanskrit does not have this Upanishad: its padachheda and grammar were made for '
        "this app in the corpus's terms, with meanings from the corpus's dictionary (DCS, Oliver Hellwig "
        '2010-2024, CC BY 4.0).')

BOOKS = [
    dict(id='bg', src='gita.json', glossary=None, title='The Bhagavad Gita', deva='श्रीमद्भगवद्गीता',
         short='Bhagavad Gita', tag='Gita', chapter='Chapter', verse='verse', verses='verses',
         sub='Besant translation, padachheda', notes='notes',
         about=['Sanskrit text and translation: Annie Besant, The Bhagavad-Gita, 4th edition (1922), public '
                'domain, as proofread on Wikisource.',
                'Padachheda, grammar and meanings: the Digital Corpus of Sanskrit (DCS), Oliver Hellwig '
                '2010-2024, CC BY 4.0.',
                "Chapter 13 follows Besant's numbering (35 verses: Arjuna's question is verse 1)."]),
    dict(id='ys', src='ys.json', glossary='glossary_ys.tsv', title='The Yoga Sutras of Patanjali',
         deva='पातञ्जलयोगसूत्राणि', short='Yoga Sutra', tag='Sutras', chapter='Pada', verse='sutra',
         verses='sutras', sub='Vivekananda translation, padachheda', notes='commentary',
         about=["Sanskrit text, translation and commentary: Swami Vivekananda, Raja-Yoga (1896), Patanjali's "
                'Yoga Aphorisms, public domain, as proofread on Wikisource (The Complete Works of Swami '
                'Vivekananda, volume 1).',
                'Padachheda, grammar and meanings: the Digital Corpus of Sanskrit (DCS), Oliver Hellwig '
                '2010-2024, CC BY 4.0. The corpus leaves some sutras out and analyses others only in part; '
                'those were analysed for this app in the same terms.',
                "The numbering is Vivekananda's: 51, 55, 56 and 33 sutras. He counts 3.22, and gives the "
                'disputed 4.16 in a note, so his 4.16 to 4.33 are 4.17 to 4.34 in most editions.']),
    dict(id='av', src='av.json', glossary='glossary_av.tsv', title='The Ashtavakra Gita', deva='अष्टावक्रगीता',
         short='Ashtavakra Gita', tag='Ashtavakra', chapter='Chapter', verse='verse', verses='verses',
         sub='Richards translation, padachheda', notes='notes',
         about=['Translation: John Richards (1994), presented by him to the public domain, as on Wikisource.',
                'Sanskrit text, padachheda, grammar and meanings: the Digital Corpus of Sanskrit (DCS), Oliver '
                'Hellwig 2010-2024, CC BY 4.0, which has the whole text verse by verse; the Devanagari is written '
                'from it. Eight verses where the corpus has a typo or leaves words out were analysed for this app.',
                'The book has no chapter titles: a chapter is listed by who speaks and the first words of its '
                'translation.']),
] + [dict(id=bid, src='up_%s.json' % bid, glossary='glossary_up.tsv', title='The %s Upanishad' % name, deva=deva,
          short='%s Upanishad' % name if len(name) < 10 else name, tag=name, chapter=chapter, verse=verse,
          verses=verse + 's', sub='Hume translation, padachheda', notes='notes', labels=labels,
          about=[HUME, WIKISOURCE, words] + extra)
     for bid, name, deva, chapter, verse, labels, words, extra in [
    ('isha', 'Isha', 'ईशोपनिषत्', 'Chapter', 'verse', None, HAND, []),
    ('katha', 'Katha', 'कठोपनिषत्', 'Valli', 'verse', None, DCS_UP,
     ['The six vallis are numbered 1 to 6, as Hume numbers them; editions that count two adhyayas of three '
      'vallis call vallis 4 to 6 2.1 to 2.3.']),
    ('mundaka', 'Mundaka', 'मुण्डकोपनिषत्', 'Part', 'verse', '1.1,1.2,2.1,2.2,3.1,3.2', DCS_UP,
     ['The six parts are the khandas, numbered by mundaka and khanda (Part 2.1 is the second mundaka, first '
      'khanda); a verse is cited as Mundaka 2.1.1. Wikisource prints 2.2.7 as two verses; '
      'it is one here, as in Hume and most editions.']),
    ('mandukya', 'Mandukya', 'माण्डूक्योपनिषत्', 'Chapter', 'section', None, HAND, []),
    ('shvet', 'Shvetashvatara', 'श्वेताश्वतरोपनिषत्', 'Chapter', 'verse', None, DCS_UP,
     ['Where the editions differ (2.6, 3.17, 6.16), the Sanskrit is the reading Hume translates.'])]]

# IAST letters the reader's system font may lack, written the way Besant writes them (Krishna, Ârya)
FOLD = [('ṛ', 'ri'), ('Ṛ', 'Ri'), ('ṝ', 'rî'), ('ḷ', 'li'), ('ṣ', 'sh'), ('Ṣ', 'Sh'), ('ś', 'sh'), ('Ś', 'Sh'),
        ('ṇ', 'n'), ('Ṇ', 'N'), ('ṭ', 't'), ('Ṭ', 'T'), ('ḍ', 'd'), ('Ḍ', 'D'), ('ḥ', 'h'), ('ṃ', 'm'),
        ('ṁ', 'm'), ('ṅ', 'n'), ('ñ', 'n'), ('ā', 'â'), ('Ā', 'Â'), ('ī', 'î'), ('Ī', 'Î'), ('ū', 'û'),
        ('Ū', 'Û'), ('ē', 'e'), ('ō', 'o'), ('’', "'"), ('‘', "'"), ('“', '"'),
        ('”', '"'), ('—', ' - '), ('–', '-'), ('ﾱ', 'li')]


def clean(s):
    s = re.sub(r'[\t\n\r\x1e\x1f]+', ' ', s or '').strip()
    for a, b in FOLD:
        s = s.replace(a, b)
    return s


def deva(s):
    return re.sub(r'[\t\n\r\x1e\x1f~]+', ' ', s or '').strip()


def merge_tail(row):
    """'॥', '१२', '॥' at the end of a line as one item, so the verse number never breaks"""
    if len(row) >= 3 and row[-1]['d'] == '॥' and row[-3]['d'] == '॥' and 'w' not in row[-2]:
        return row[:-3] + [{'d': '॥ %s ॥' % row[-2]['d']}]
    return row


def groups(t):
    """the DCS words of a printed word, cut into padas: compound members and a negative prefix go
    with the word after them (as build_data.py joins them for the padachheda)"""
    out, cur = [], []
    for w in t['w']:
        cur.append(w)
        if not (w['gram'].startswith('first part of a compound') or w['gram'] == 'negative prefix'):
            out.append(cur); cur = []
    if cur:
        out.append(cur)
    return out


def cut(s, n):
    s = clean(s)
    if len(s) <= n:
        return s
    s = s[:n]
    return (s.rsplit(';', 1)[0] if ';' in s else s.rsplit(' ', 1)[0]).rstrip(' ;,')


class Table:
    """strings to numbers, the most frequent first (numbered once all are counted)"""
    def __init__(self):
        self.count, self.order = {}, None

    def key(self, s):
        self.count[s] = self.count.get(s, 0) + 1
        return s

    def number(self):
        ranked = sorted(self.count, key=lambda s: (-self.count[s], s))
        self.order = {s: k for k, s in enumerate(ranked)}
        return ranked


MARK = re.compile('\x02([GL])(.*?)\x03', re.S)     # a string to number once the tables are counted


def verse_records(book, ch, v, GRAM, LEX):
    ref = '%d.%d' % (ch['n'], v['v'])
    lines, toks = [], []
    for row in v['lines']:
        items = []
        for t in merge_tail(row):
            if 'w' in t:
                toks.append(t)
                items.append(deva(t['d']))
            else:
                items.append('~' + deva(t['d']))
        lines.append('\x1f'.join(items))
    notes = '\x1f'.join(clean(n) for n in v['notes'])
    out = ['\t'.join(['V', book['id'], ref, clean(v.get('en_speaker') or ''), clean(v['en']), notes,
                      '\x1e'.join(lines), str(len(toks))])]
    for t in toks:
        padas, gs = t['p'] or [t['d']], groups(t)
        if len(padas) == len(gs):
            units = [(p, pada_gloss(g)) for p, g in zip(padas, gs)]
        else:                              # no split for this word: one gloss for all of it
            units = [(t['d'], ' '.join(pada_gloss(g) for g in gs))]
        words = []
        for w in t['w']:
            sense, mean = w['sense'], w['mean']
            if not sense and not mean:     # a word the dictionary lacks: the glossary's meaning
                mean = gloss.base_meaning(w)
            gram = GRAM.key(clean(w['gram']))
            lex = LEX.key(deva(w['ld'] if w['ld'] != w['d'] else '') + '\x1f' + cut(mean, MEAN_MAX))
            words.append('\x1f'.join([deva(w['d']), '\x02G' + gram + '\x03', cut(sense, 60), '\x02L' + lex + '\x03']))
        out.append('\t'.join(['T', deva(t['d']), '\x1e'.join(deva(p) + '\x1f' + clean(g) for p, g in units),
                              '\x1e'.join(words)]))
    return ref, out


def chapter_name(ch):
    """the colophon's "... अर्जुनविषादयोगो नाम": the word before नाम; after an avagraha (ऽ) the elided
    अ comes back (संवादेऽर्जुन... is संवादे + अर्जुन...)"""
    if ch.get('name'):
        return ch['name']
    m = re.search(r'(\S+)ो\s*नाम', ' '.join(ch.get('colophon_deva', [])))
    if not m:
        return ''
    name = m.group(1)
    if 'ऽ' in name:
        name = 'अ' + name.split('ऽ')[-1]
    return name + 'ः'


def chapter_title(ch):
    t = ch['title'].replace('INDESCTRUCTIBLE', 'INDESTRUCTIBLE')
    if not t.isupper():
        return t
    return ' '.join(w if k == 0 or w.lower() not in SMALL else w.lower() for k, w in enumerate(t.title().split()))


def with_offsets(blobs):
    """the blobs after a first line that gives the byte offset of each (counting that line too)"""
    head = b''
    while True:
        offs, pos = [], len(head)
        for b in blobs:
            offs.append(pos); pos += len(b)
        new = (' '.join(map(str, offs)) + '\n').encode('ascii')
        if new == head:
            return head + b''.join(blobs)
        head = new


def cut_files(blobs, target):
    """consecutive blobs in groups of up to target bytes (a blob larger than that alone): the index
    of the first blob of each group, and the groups"""
    firsts, groups, cur, size = [], [], [], 0
    for k, b in enumerate(blobs):
        if cur and size + len(b) > target:
            groups.append(cur); cur, size = [], 0
        if not cur:
            firsts.append(k)
        cur.append(b); size += len(b)
    if cur:
        groups.append(cur)
    return firsts, groups


def chapter_labels(book, src):
    if book.get('labels') is not None:
        return book['labels']
    return '-' if len(src['chapters']) == 1 else ''


def book_files(book):
    """the book's files (name -> bytes), its books.txt fields, and figures for the report"""
    src = json.load(open(os.path.join(SOURCES, book['src']), encoding='utf-8'))
    gloss.use_glossary(book['glossary'])
    GRAM, LEX = Table(), Table()
    head, verses = [], []
    for ch in src['chapters']:
        head.append('\t'.join(['C', str(ch['n']), str(len(ch['verses'])), chapter_title(ch), chapter_name(ch)]))
        for v in ch['verses']:
            _ref, lines = verse_records(book, ch, v, GRAM, LEX)
            verses.append('\n'.join(lines) + '\n')
    gloss.use_glossary(None)
    grams, lexicon = GRAM.number(), LEX.number()
    table = {'G': GRAM.order, 'L': LEX.order}
    blobs = [MARK.sub(lambda m: str(table[m.group(1)][m.group(2)]), t).encode('utf-8') for t in verses]
    vfirst, vgroups = cut_files(blobs, VERSE_FILE)
    entries = [('%d\t%s\n' % (k, e)).encode('utf-8') for k, e in enumerate(lexicon)]
    xfirst, xgroups = cut_files(entries, LEX_FILE)
    bid = book['id']
    files = {}
    head += ['F\t' + ' '.join(map(str, vfirst)), 'X\t' + ' '.join(map(str, xfirst))]
    files[bid + '-head.txt'] = ('\n'.join(head) + '\n').encode('utf-8')
    files[bid + '-g.txt'] = ('\n'.join(grams) + '\n').encode('utf-8')
    for k, g in enumerate(xgroups):
        files['%s-x%02d.txt' % (bid, k)] = with_offsets(g)
    for k, g in enumerate(vgroups):
        files['%s-v%02d.txt' % (bid, k)] = with_offsets(g)
    for name, blob in files.items():
        assert len(blob) <= FILE_MAX, (name, len(blob))
        assert re.fullmatch(r'[a-z0-9]+-[a-z0-9]+\.txt', name), name
        assert b'\r' not in blob and not blob.startswith(b'\x01') and b'\n\x01' not in blob, name
    records = [b'\x01%s\t%d\n' % (name.encode('ascii'), blob.count(b'\n')) + blob for name, blob in files.items()]
    bundle = b''.join(records)
    stamp = hashlib.sha1(bundle).hexdigest()[:12]
    parts = cut_parts(records)
    pnames = ['pack-%s.txt' % bid] if len(parts) == 1 else ['pack-%s-%d.txt' % (bid, k + 1) for k in range(len(parts))]
    total = len(blobs)
    fields = ['B', bid, book['title'], book['deva'], book['short'], book['tag'], book['chapter'], book['verse'],
              book['verses'], book['sub'], book['notes'], str(len(src['chapters'])), str(total),
              chapter_labels(book, src), ','.join(pnames), stamp, str(len(bundle))]
    about = ['\t'.join(['A', bid, clean(p)]) for p in book['about']]
    info = dict(verses=total, vfiles=len(vgroups), vmax=max(len(files['%s-v%02d.txt' % (bid, k)]) for k in range(len(vgroups))),
                xfiles=len(xgroups), grams=len(grams), lex=len(lexicon), bundle=len(bundle),
                longest=max(len(l) for b in blobs for l in b.split(b'\n')), files=len(files),
                parts=len(parts), pmax=max(len(p) for p in parts))
    return files, dict(zip(pnames, parts)), fields, about, info


def cut_parts(records):
    """the bundle's file records as parts of at most PART_MAX bytes, each cut between two files"""
    parts, cur = [], b''
    for r in records:
        assert len(r) <= PART_MAX, len(r)
        if cur and len(cur) + len(r) > PART_MAX:
            parts.append(cur)
            cur = b''
        cur += r
    parts.append(cur)
    return parts


def main():
    os.makedirs(DATA, exist_ok=True)
    for f in os.listdir(DATA):           # this script's files, and those of earlier versions
        if re.match(r'^(v\d\d\d|x\d\d|gita\d\d|pool\d\d|poolidx|index|chapters|books|gram|about|pack-[a-z0-9]+(-\d+)?)\.txt$', f):
            os.remove(os.path.join(DATA, f))
    books_txt, about_txt, report = [], ['\t'.join(['A', '*', clean(p)]) for p in ABOUT], []
    for book in BOOKS:
        files, parts, fields, about, info = book_files(book)
        for name, part in parts.items():
            assert len(part) <= PART_MAX, (name, len(part))
            open(os.path.join(DATA, name), 'wb').write(part)
        books_txt.append('\t'.join(fields))
        about_txt += about
        report.append(f"  {book['id']}: {info['verses']} verses in {info['vfiles']} files of at most {info['vmax']} B, "
                      f"lexicon {info['lex']} entries in {info['xfiles']} files, {info['grams']} grammar labels; "
                      f"bundle {info['bundle'] / 1e3:.0f} KB ({info['files']} files"
                      + (f"; {info['parts']} parts of at most {info['pmax'] / 1e3:.0f} KB" if info['parts'] > 1 else '')
                      + f"); longest line {info['longest']} B")
    with open(os.path.join(DATA, 'books.txt'), 'w', encoding='utf-8', newline='\n') as fh:
        fh.write('\n'.join(books_txt) + '\n')
    with open(os.path.join(DATA, 'about.txt'), 'w', encoding='utf-8', newline='\n') as fh:
        fh.write('\n'.join(about_txt) + '\n')
    total = sum(int(l.split('\t')[16]) for l in books_txt)
    print(f'{len(BOOKS)} books, bundles {total / 1e6:.2f} MB:')
    print('\n'.join(report))


if __name__ == '__main__':
    main()
