"""Write the app's data files (data/) from the books' sources/*.json: plain text, no pictures.

    python -I tools/write_data.py      # after build_data.py (the Gita) and build_ys.py (the Yoga Sutras)

The reader draws Devanagari itself with the .ttf picked in Ink App settings (Tiro Devanagari Hindi,
checked on the device: conjuncts and vowel signs come out right), so the Devanagari goes in as
UTF-8 text and the app lays it out.

BOOKS below is the library, in the order the app lists it. A new book is a build script that
writes sources/<book>.json in gita.json's shape, plus an entry here.

The verses of all the books are cut into one pool of small files: when the reader cannot seek in
a file, the app reads it from the top up to the verse, and that must stay quick (0.2's 900 KB
files took up to 15 s). A package holds at most 128 data files, so the books share them.

data/books.txt      B<TAB>id<TAB>title<TAB>Devanagari title<TAB>short title<TAB>tag<TAB>chapter word
                      <TAB>verse word<TAB>verses word<TAB>subtitle<TAB>notes kind (notes | commentary)
                    C<TAB>id<TAB>n<TAB>verses<TAB>title<TAB>Devanagari name     (a chapter)
                    A<TAB>id<TAB>paragraph                                     (About; id * for all)
data/index.txt      "fff oooooo": verse k of the library is record k (fixed width): its file and byte
                    offset; the books follow each other in BOOKS order (the verse's V line says which
                    book and verse it is, and the app checks that)
data/gram.txt       the grammar labels ("noun, masculine nominative singular"): line k is label k; the
                    app reads it once, and a word gives its grammar as k
data/xNN.txt        the lexicon: entry k is in file k // X (X: books.txt's X line), its line k % X after
                    the first; the first line is the byte offsets of the entries in the file. An entry
                    is "k\tbase form (Devanagari, empty when it is the word itself)\x1fdictionary
                    meaning". The word page seeks to its entries; without seek it reads the file from
                    the top, and the most frequent entries come first, so that mostly stops early.
data/vNNN.txt       a verse is one V line, then one T line per printed word:
  V<TAB>book<TAB>ref<TAB>speaker<TAB>english<TAB>notes<TAB>shloka<TAB>n
    notes separated by \\x1f (Besant's footnotes, or Vivekananda's commentary, a paragraph each);
    shloka = lines separated by \\x1e, a line = items separated by \\x1f, an item is a printed
    word, or punctuation marked with a leading ~ (। or ॥ १२ ॥)
  T<TAB>printed word<TAB>padas<TAB>words
    padas: pada\\x1fgloss, separated by \\x1e (the padachheda of this word, with the short meaning)
    words: word\\x1fgrammar k\\x1fsense\\x1flexicon k, separated by \\x1e (the word page)
English is folded to the letters the reader's system font has (Krishna, Ârya), as Besant writes it.
"""
import json, os, re, sys

HERE = os.path.dirname(os.path.abspath(__file__))
APP = os.path.dirname(HERE)
SOURCES = os.path.join(APP, 'sources')
DATA = os.path.join(APP, 'data')
sys.path.insert(0, HERE)
import gloss  # noqa: E402
from gloss import pada_gloss  # noqa: E402

LEX_FILES = 20               # the lexicon (about 200 KB) in files of about 10 KB
FILES_MAX = 128 - 4 - LEX_FILES - 2   # xtpack takes 128 data files: banks.tsv, books.txt, index.txt, gram.txt,
                                      # the lexicon, and two spare
SMALL = {'of', 'the', 'and', 'by', 'from', 'between', 'a', 'to', 'in'}
MEAN_MAX = 160               # dictionary meanings on the word page are cut here

ABOUT = [
    'The short meaning under each word is a gloss made for this app from the word analysis. '
    'Long press a word for its full grammar and dictionary meanings.',
    'Devanagari: drawn by the reader with the .ttf picked in Ink App settings (Tiro Devanagari Hindi, '
    'SIL Open Font License).',
    'Everything is on the reader: no Wi-Fi is used.',
]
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
]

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


GRAM, LEX = Table(), Table()
MARK = re.compile('\x02([GL])(.*?)\x03', re.S)     # a string to number once the tables are counted


def verse_records(book, ch, v):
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


def main():
    os.makedirs(DATA, exist_ok=True)
    for f in os.listdir(DATA):           # this script's files, and those of earlier versions
        if re.match(r'^(v\d\d\d|x\d\d|gita\d\d|pool\d\d|poolidx|index|chapters|books|gram)\.txt$', f):
            os.remove(os.path.join(DATA, f))
    verses, books_txt = [], []
    for bi, book in enumerate(BOOKS, 1):
        src = json.load(open(os.path.join(SOURCES, book['src']), encoding='utf-8'))
        gloss.use_glossary(book['glossary'])
        books_txt.append('\t'.join(['B', book['id'], book['title'], book['deva'], book['short'], book['tag'],
                                    book['chapter'], book['verse'], book['verses'], book['sub'], book['notes']]))
        for ch in src['chapters']:
            books_txt.append('\t'.join(['C', book['id'], str(ch['n']), str(len(ch['verses'])), chapter_title(ch),
                                        chapter_name(ch)]))
            for v in ch['verses']:
                ref, lines = verse_records(book, ch, v)
                verses.append((bi, ch['n'], v['v'], '\n'.join(lines) + '\n'))
        books_txt += ['\t'.join(['A', book['id'], clean(p)]) for p in book['about']]
    gloss.use_glossary(None)
    books_txt += ['\t'.join(['A', '*', clean(p)]) for p in ABOUT]
    grams, lexicon = GRAM.number(), LEX.number()
    per = -(-len(lexicon) // LEX_FILES)
    books_txt.append('X\t%d' % per)
    table = {'G': GRAM.order, 'L': LEX.order}
    verses = [(b, c, v, MARK.sub(lambda m: str(table[m.group(1)][m.group(2)]), text).encode('utf-8'))
              for b, c, v, text in verses]
    total = sum(len(b) for *_k, b in verses)
    target = max(12_000, total // FILES_MAX + 1)
    while True:                          # files as small as the file count allows
        index, files, cur, cur_bytes = [], [], [], 0
        for b, c, v, blob in verses:
            if cur and cur_bytes + len(blob) > target:
                files.append(cur); cur, cur_bytes = [], 0
            index.append((b, c, v, len(files) + 1, cur_bytes))
            cur.append(blob); cur_bytes += len(blob)
        if cur:
            files.append(cur)
        if len(files) <= FILES_MAX:
            break
        target = int(target * 1.05)
    for k, parts in enumerate(files):
        open(os.path.join(DATA, 'v%03d.txt' % (k + 1)), 'wb').write(b''.join(parts))
    with open(os.path.join(DATA, 'index.txt'), 'w', encoding='ascii', newline='\n') as fh:
        for b, c, v, f, off in index:
            fh.write('%03d %06d\n' % (f, off))
    with open(os.path.join(DATA, 'books.txt'), 'w', encoding='utf-8', newline='\n') as fh:
        fh.write('\n'.join(books_txt) + '\n')
    with open(os.path.join(DATA, 'gram.txt'), 'w', encoding='utf-8', newline='\n') as fh:
        fh.write('\n'.join(grams) + '\n')
    lex_sizes = []
    for k0 in range(0, len(lexicon), per):
        entries = [('%d\t%s\n' % (k, lexicon[k])).encode('utf-8') for k in range(k0, min(k0 + per, len(lexicon)))]
        head = b''
        while True:                      # the offsets count the line of offsets itself
            offs, pos = [], len(head)
            for e in entries:
                offs.append(pos); pos += len(e)
            new = (' '.join(map(str, offs)) + '\n').encode('ascii')
            if new == head:
                break
            head = new
        blob = head + b''.join(entries)
        open(os.path.join(DATA, 'x%02d.txt' % (k0 // per)), 'wb').write(blob)
        lex_sizes.append(len(blob))
    biggest = max(sum(len(p) for p in parts) for parts in files)
    longest = max(len(l) for *_k, b in verses for l in b.split(b'\n'))
    per_book = {book['id']: sum(1 for b, *_r in verses if b == bi) for bi, book in enumerate(BOOKS, 1)}
    print(f'{len(index)} verses {per_book} in {len(files)} files of at most {biggest} bytes, '
          f'{total / 1e6:.2f} MB; longest line {longest} B; {len(grams)} grammar labels; lexicon of '
          f'{len(lexicon)} entries in {len(lex_sizes)} files of at most {max(lex_sizes)} bytes')


if __name__ == '__main__':
    main()
