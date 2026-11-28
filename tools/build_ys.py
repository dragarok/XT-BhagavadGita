"""Build sources/ys.json: Patanjali's Yoga Sutras with their words, from open sources.

    python -I tools/build_ys.py            # after tools/fetch_sources.py
    python -I tools/build_ys.py --todo     # the sutras tools/ys_words.txt still has to analyse

- Swami Vivekananda, Raja-Yoga (1896), "Patanjali's Yoga Aphorisms", as proofread on English
  Wikisource (The Complete Works of Swami Vivekananda, volume 1; public domain): every sutra in
  Devanagari, his translation and commentary, and the editors' footnotes. The numbering is his:
  51, 55, 56 and 33 sutras. He counts 3.22 (एतेन शब्दाद्यन्तर्धानमुक्तम्), and the disputed 4.16 is
  only in a footnote, so his 4.16-4.33 are 4.17-4.34 in most editions.
- The Digital Corpus of Sanskrit (Oliver Hellwig, CC BY 4.0): the Yogasutra's words, split out of
  sandhi, with base form and grammar. It leaves out nine sutras (1.41-43, 1.45, 3.22 and
  4.20-23 in Vivekananda's numbering) and analyses about forty more only in part: words without
  case or number, words without their unsandhied form.
- tools/ys_words.txt: the analysis of those sutras, written for this app in the corpus's terms
  (lemma, part of speech, case, gender, number). The corpus's dictionary gives the meanings.

Each sutra is matched with its corpus sentence by sound, then its printed words with the corpus
words letter by letter, as build_data.py does for the Gita.

Input: sources/cache/ (tools/fetch_sources.py). Output: sources/ys.json, in gita.json's shape.
"""
import collections, csv, difflib, json, os, re, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import build_data as B  # noqa: E402

CACHE = B.CACHE
OUT = os.path.join(B.APP, 'sources', 'ys.json')
WORDS = os.path.join(HERE, 'ys_words.txt')
SUTRAS = [51, 55, 56, 33]                       # Vivekananda's numbering
NAMES = ['समाधिपादः', 'साधनपादः', 'विभूतिपादः', 'कैवल्यपादः']
SUTRA_LINE = re.compile(r'^(.*?)\s*॥\s*([०-९]+)\s*॥\s*$')
# the printed text, put right: a compound printed as two words (its first part would get no
# words), and a typo of the transcription
CORRECT = {'1.40': [('परमाणु परम', 'परमाणुपरम')], '3.35': [('ह्रदये', 'हृदये')]}
DEVA_RUN = re.compile(r'[ऀ-ॿ]+(?:[\s।॥]+[ऀ-ॿ]+)*')


def deva_digits(s):
    return int(s.translate(B.DEVA_DIGITS))


def roman(s):
    """Devanagari quoted in English text, as IAST (the reader's system font has no Devanagari)"""
    return DEVA_RUN.sub(lambda m: B.S.transliterate(m.group(0), B.S.DEVANAGARI, B.S.IAST).replace('|', '').strip(), s)


# ---------------------------------------------------------------- Vivekananda (Wikisource)

def viv_chapter(n):
    """the sutras of a chapter: Devanagari, translation, commentary paragraphs, footnote numbers"""
    lines = B.page_lines(os.path.join(CACHE, 'vivekananda', 'ch%d.json' % n))
    i = next(k for k, l in enumerate(lines) if re.fullmatch(r'CHAPTER [IV]+', l))
    title = lines[i + 1]
    sutras, notes, cur, in_notes, problems = [], [], None, False, []
    for l in lines[i + 2:]:
        if l == '[edit]':
            continue
        if l == 'Notes' or l.startswith('↑'):
            in_notes = True
            if l.startswith('↑'):
                notes.append(l.lstrip('↑ ').strip())
            continue
        if in_notes:                              # a footnote over several lines (the 4.16 one)
            if notes:
                notes[-1] += ' ' + l
            continue
        m = SUTRA_LINE.match(l)
        if m and B.DEVA.search(m.group(1)):
            cur = {'v': deva_digits(m.group(2)), 'deva': m.group(1).replace('-', '').strip(), 'en': None, 'comm': []}
            sutras.append(cur)
            continue
        if cur is None:
            continue
        if cur['en'] is None:
            m = re.match(r'^(\d+)\.\s*(.*)$', l)
            if m:
                if int(m.group(1)) != cur['v']:
                    problems.append(f'{n}.{cur["v"]}: translation numbered {m.group(1)}')
                cur['en'] = m.group(2)
                continue
            problems.append(f'{n}.{cur["v"]}: no numbered translation, took {l[:40]!r}')
            cur['en'] = l
            continue
        cur['comm'].append(l)
    for s in sutras:
        for a, b in CORRECT.get(f'{n}.{s["v"]}', []):
            if a not in s['deva']:
                problems.append(f'{n}.{s["v"]}: correction {a!r} no longer applies')
            s['deva'] = s['deva'].replace(a, b)
    for s in sutras:                              # footnote markers [k] -> the note itself, after the commentary
        refs = [int(k) for k in re.findall(r'\[(\d+)\]', ' '.join([s['en']] + s['comm']))]
        s['en'] = re.sub(r'\s*\[\d+\]', '', s['en']).strip()
        s['comm'] = [re.sub(r'\s*\[\d+\]', '', c).strip() for c in s['comm']]
        s['notes'] = [notes[k - 1] for k in refs if 0 < k <= len(notes)]
    return {'title': title, 'sutras': sutras, 'problems': problems}


# ---------------------------------------------------------------- the corpus, and its gaps

def defects(sent):
    """why a corpus sentence can't be used as it is: words without grammar or unsandhied form,
    or letters of the sutra that no word covers"""
    out = []
    covered = ''.join(t['form'] for t in sent['tokens'])
    letters = lambda s: re.sub(r"[^a-zāīūṛṝḷṃḥṅñṭḍṇśṣ]", '', s)
    if len(letters(covered)) < 0.9 * len(letters(sent['text'])):
        out.append('words missing')
    for t in sent['tokens']:
        for w in t['words']:
            if w['form'] == '_' or w['unsandhied'] in ('_', ''):
                out.append(f'{w["lemma"]}: no form')
            elif w['upos'] in ('NOUN', 'ADJ', 'PRON', 'VERB') and not w['feats']:
                out.append(f'{w["lemma"]}: no grammar')
    return out


def match_sentences(sutras, sents):
    """each corpus sentence -> the sutra it is (in order; some sutras have none)"""
    keys = [B.norm(B.slp_of_deva(s['deva'])) for s in sutras]
    of_sutra, j, report = {}, 0, []
    for s in sents:
        key = B.norm(B.slp_of_iast(s['text']))
        best, bi = 0, None
        for k in range(j, min(len(sutras), j + 8)):
            r = difflib.SequenceMatcher(None, key, keys[k], autojunk=False).ratio()
            if r > best:
                best, bi = r, k
        if bi is None or best < 0.6:
            report.append(f'corpus sentence not placed: {s["text"]} ({best:.2f})')
            continue
        of_sutra.setdefault(sutras[bi]['v'], []).append(s)
        j = bi + 1
    return of_sutra, report


# ---------------------------------------------------------------- tools/ys_words.txt

FEATS = {'Nom': 'Case=Nom', 'Acc': 'Case=Acc', 'Ins': 'Case=Ins', 'Dat': 'Case=Dat', 'Abl': 'Case=Abl',
         'Gen': 'Case=Gen', 'Loc': 'Case=Loc', 'Voc': 'Case=Voc', 'Cpd': 'Case=Cpd',
         'Masc': 'Gender=Masc', 'Fem': 'Gender=Fem', 'Neut': 'Gender=Neut',
         'Sg': 'Number=Sing', 'Du': 'Number=Dual', 'Pl': 'Number=Plur',
         'Part': 'VerbForm=Part', 'Gdv': 'VerbForm=Gdv', 'Conv': 'VerbForm=Conv', 'Inf': 'VerbForm=Inf',
         'Past': 'Tense=Past', 'Pres': 'Tense=Pres', 'Fut': 'Tense=Fut', 'Impf': 'Tense=Impf', 'Aor': 'Tense=Aor',
         'Pass': 'Voice=Pass', 'Ind': 'Mood=Ind', 'Opt': 'Mood=Opt', 'Imp': 'Mood=Imp',
         '1': 'Person=1', '2': 'Person=2', '3': 'Person=3'}
UPOS = {'NOUN', 'ADJ', 'PRON', 'VERB', 'ADV', 'PART', 'CONJ', 'NUM', 'ADP', 'INTJ'}


def load_words(path=WORDS):
    """'= 1.41' starts a sutra; then a line per printed word of the corpus kind:
    surface<TAB>word ; word ; ...   with   word = unsandhied lemma[#id] UPOS feats|-"""
    out, cur, errors = {}, None, []
    for no, line in enumerate(open(path, encoding='utf-8'), 1):
        line = line.rstrip('\n')
        if not line.strip() or line.lstrip().startswith('#'):
            continue
        if line.startswith('= '):
            cur = {'text': '', 'tokens': []}
            out[line[2:].strip()] = cur
            continue
        surface, _, rest = line.partition('\t')
        if cur is None or not rest:
            errors.append(f'{os.path.basename(path)}:{no}: {line!r}')
            continue
        tok = {'form': surface.strip(), 'words': []}
        for part in rest.split(';'):
            bits = part.split()
            if len(bits) != 4 or bits[2] not in UPOS:
                errors.append(f'{os.path.basename(path)}:{no}: bad word {part.strip()!r}')
                continue
            un, lemma, upos, feats = bits
            lemma, _, lid = lemma.partition('#')
            bad = [f for f in feats.split(',') if f != '-' and f not in FEATS]
            if bad:
                errors.append(f'{os.path.basename(path)}:{no}: unknown feature {bad}')
            tok['words'].append({'form': un, 'lemma': lemma, 'upos': upos, 'lemma_id': lid, 'sem': '',
                                 'feats': '|'.join(FEATS[f] for f in feats.split(',') if f in FEATS),
                                 'unsandhied': un})
        cur['tokens'].append(tok)
        cur['text'] = (cur['text'] + ' ' + tok['form']).strip()
    if errors:
        sys.exit('\n'.join(errors))
    return out


def lemma_ids(extra=()):
    """lemma -> the LemmaId the corpus uses most for it (Gita, Yogasutra and extra files); and the
    dictionary's entries per lemma, for a lemma the corpus never uses here"""
    used = collections.defaultdict(collections.Counter)
    files = [os.path.join(CACHE, 'dcs', f) for f in os.listdir(os.path.join(CACHE, 'dcs')) if f.endswith('.conllu')]
    files += [os.path.join(CACHE, 'ys', 'ys%d.conllu' % n) for n in range(1, 5)] + list(extra)
    for f in files:
        for line in open(f, encoding='utf-8'):
            p = line.rstrip('\n').split('\t')
            if len(p) == 10 and '-' not in p[0]:
                m = re.search(r'LemmaId=(\d+)', p[9])
                if m:
                    used[p[2]][m.group(1)] += 1
    entries = collections.defaultdict(list)
    with open(os.path.join(CACHE, 'dcs', 'dictionary.csv'), encoding='utf-8', errors='replace') as fh:
        for row in csv.reader(fh, delimiter='\t'):
            if len(row) >= 5 and row[0].isdigit():
                entries[row[1]].append((row[0], row[2]))
    return used, entries


def resolve(w, used, entries):
    if w['lemma_id']:
        return
    if used.get(w['lemma']):
        w['lemma_id'] = used[w['lemma']].most_common(1)[0][0]
        return
    cands = entries.get(w['lemma'], [])
    want = {'VERB': lambda g: re.search(r'[PĀ]\.', g), 'NOUN': lambda g: g in ('m', 'f', 'n', 'mn', 'mf', 'mfn'),
            'ADJ': lambda g: g == 'adj', 'PRON': lambda g: g == 'pron'}.get(w['upos'], lambda g: g == 'ind')
    pick = next((i for i, g in cands if want(g)), cands[0][0] if cands else '')
    w['lemma_id'] = pick


# ---------------------------------------------------------------- build

def build(todo=False):
    hand = load_words()
    used, entries = lemma_ids()
    chapters, report, todo_out = [], [], []
    raw = []
    for n in range(1, 5):
        viv = viv_chapter(n)
        report += viv['problems']
        nums = [s['v'] for s in viv['sutras']]
        if nums != list(range(1, SUTRAS[n - 1] + 1)):
            report.append(f'ch {n}: sutras {nums}')
        sents = B.dcs_file(os.path.join(CACHE, 'ys', 'ys%d.conllu' % n))
        of_sutra, rep = match_sentences(viv['sutras'], sents)
        report += rep
        raw.append((n, viv, of_sutra))
    all_ids, all_sems = set(), set()
    plan = {}
    for n, viv, of_sutra in raw:
        for s in viv['sutras']:
            ref = f'{n}.{s["v"]}'
            dcs = of_sutra.get(s['v'], [])
            bad = [d for x in dcs for d in defects(x)]
            if ref in hand:
                sents, src = [hand[ref]], 'hand'
            elif dcs and not bad:
                sents, src = dcs, 'dcs'
            else:
                sents, src = [], 'none'
                todo_out.append((ref, s['deva'], dcs, bad or ['not in the corpus']))
            for x in sents:
                for t in x['tokens']:
                    for w in t['words']:
                        if src == 'hand':
                            resolve(w, used, entries)
                            if not w['lemma_id']:
                                report.append(f'{ref}: {w["lemma"]} is not in the dictionary')
                        all_ids.add(w['lemma_id'])
                        all_sems.update(y for y in w['sem'].split(',') if y)
            plan[ref] = (sents, src)
    if todo:
        return todo_out
    meanings, senses = B.load_lookups(all_ids, all_sems)
    counts = collections.Counter()
    for n, viv, _of in raw:
        verses = []
        for s in viv['sutras']:
            ref = f'{n}.{s["v"]}'
            sents, src = plan[ref]
            counts[src] += 1
            v = {'v': s['v'], 'deva': ['%s ॥ %s ॥' % (s['deva'], B.S.transliterate(str(s['v']), B.S.IAST, B.S.DEVANAGARI))],
                 'speaker': None}
            btoks, dtoks, of_btok, ratio = B.match_chapter([v], sents) if sents else ([], [], {}, 0)
            if sents and ratio < 0.9:
                report.append(f'{ref}: words match the sutra at {ratio:.2f} only')
            if not sents:                          # no analysis: the printed words alone
                v['lines'] = [B.tokens_of_line(l) for l in v['deva']]
            bt_index = {k: i for i, k in enumerate(btoks)}
            lines_out = []
            for li, toks in enumerate(v['lines']):
                row = []
                for ti, t in enumerate(toks):
                    item = {'d': t['d']}
                    if not t['p']:
                        words = []
                        for d in of_btok.get(bt_index.get((0, li, ti)), []):
                            si, k = dtoks[d]
                            words += sents[si]['tokens'][k]['words']
                        item['w'] = [B.word_info(w, meanings, senses) for w in words]
                        item['p'] = [B.pada_deva(words, p) for p in B.pada_split(words)]
                        if not words:
                            report.append(f'{ref}: {t["d"]} has no words')
                    row.append(item)
                lines_out.append(row)
            notes = [roman(c) for c in s['comm']] + ['Note: ' + roman(x) for x in s['notes']]
            verses.append({'v': s['v'], 'speaker': False, 'en_speaker': None, 'lines': lines_out,
                           'en': roman(s['en'] or ''), 'en_range': None, 'notes': notes, 'src': src})
        title = ' '.join(w.capitalize() if k == 0 or w.lower() not in ('its', 'of', 'and') else w.lower()
                         for k, w in enumerate(viv['title'].lower().split()))
        title = re.sub(r':\s*(\w)', lambda m: ': ' + m.group(1).upper(), title)
        chapters.append({'n': n, 'title': title, 'name': NAMES[n - 1], 'verses': verses})
    report.append(f'sutras analysed by the corpus {counts["dcs"]}, by ys_words.txt {counts["hand"]}, '
                  f'not at all {counts["none"]}')
    return chapters, report


def show_todo(items):
    for ref, deva, dcs, why in items:
        print(f'= {ref}\t{deva}\t{B.S.transliterate(deva, B.S.DEVANAGARI, B.S.IAST)}')
        print(f'#   ({"; ".join(why)})')
        for x in dcs:
            for t in x['tokens']:
                ws = ' ; '.join(f'{w["unsandhied"]} {w["lemma"]} {w["upos"]} {w["feats"] or "-"}' for w in t['words'])
                print(f'#   {t["form"]}\t{ws}')


if __name__ == '__main__':
    if '--todo' in sys.argv:
        items = build(todo=True)
        show_todo(items)
        print(f'# {len(items)} sutras to analyse', file=sys.stderr)
        sys.exit(0)
    chapters, report = build()
    print('\n'.join(report))
    total = sum(len(c['verses']) for c in chapters)
    words = sum(1 for c in chapters for v in c['verses'] for row in v['lines'] for t in row if 'w' in t)
    empty = sum(1 for c in chapters for v in c['verses'] for row in v['lines'] for t in row if 'w' in t and not t['w'])
    print(f'{total} sutras; printed words without a split: {empty} of {words}')
    json.dump({'chapters': chapters,
               'sources': {
                   'translation': 'Swami Vivekananda, Raja-Yoga (1896), "Patanjali\'s Yoga Aphorisms", public domain; '
                                  'text as proofread on Wikisource (The Complete Works of Swami Vivekananda, volume 1)',
                   'words': 'Digital Corpus of Sanskrit (DCS), Oliver Hellwig 2010-2024, CC BY 4.0 '
                            '(github.com/OliverHellwig/sanskrit); tools/ys_words.txt for the sutras it lacks'}},
              open(OUT, 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
    print('wrote', OUT, os.path.getsize(OUT), 'bytes')
