"""Build sources/av.json: the Ashtavakra Gita with its words, from open sources.

    python -I tools/build_av.py            # after tools/fetch_sources.py
    python -I tools/build_av.py --todo     # the verses tools/av_words.txt still has to analyse

- The Digital Corpus of Sanskrit (Oliver Hellwig, CC BY 4.0) has the whole text, verse by verse
  (sent_counter) and half-verse by half-verse, every word analysed. So it gives the Sanskrit as
  well as its words, and the two agree to the letter. The Devanagari is written from its IAST the
  way most editions write it: a word joins the next when that starts with a vowel (tasmād aham
  āse: तस्मादहमासे) or an avagraha (viduṣo 'pi: विदुषोऽपि), or when it ends in r (muktir bhaviṣyati:
  मुक्तिर्भविष्यति); any other final consonant keeps its virama (etad brūhi: एतद् ब्रूहि).
- tools/av_words.txt: analyses written for this app, in the corpus's terms, for verses the
  corpus analyses badly (build_ys.py's format; one entry covers a verse's two half-verses).
- John Richards' translation (1994; "presented to the public domain" by him), from English
  Wikisource. It numbers the verses as the corpus does: 298 in 20 chapters.
- Sanskrit Wikisource's text is a check only: verses that differ much from the corpus's are
  reported (that transcription has typos of its own, and spaces where editions have none).

The book has no chapter titles. A chapter is named in Sanskrit by its number (प्रथमं प्रकरणम्),
and in English by who speaks and the first words of Richards' translation.

Input: sources/cache/ (tools/fetch_sources.py). Output: sources/av.json, in gita.json's shape.
"""
import collections, difflib, html, json, os, re, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import build_data as B  # noqa: E402
import build_ys as Y  # noqa: E402

CACHE = B.CACHE
OUT = os.path.join(B.APP, 'sources', 'av.json')
WORDS = os.path.join(HERE, 'av_words.txt')
CHAPTERS = 20
FILES = [os.path.join(CACHE, 'av', 'av%02d.conllu' % n) for n in range(1, CHAPTERS + 1)]
ORDINALS = ['प्रथमं', 'द्वितीयं', 'तृतीयं', 'चतुर्थं', 'पञ्चमं', 'षष्ठं', 'सप्तमं', 'अष्टमं', 'नवमं', 'दशमं',
            'एकादशं', 'द्वादशं', 'त्रयोदशं', 'चतुर्दशं', 'पञ्चदशं', 'षोडशं', 'सप्तदशं', 'अष्टादशं',
            'एकोनविंशं', 'विंशं']
SPEAKERS = {'janaka': 'Janaka', 'aṣṭāvakra': 'Ashtavakra'}
CONSONANT_END = re.compile(r'(?:[kgcjṭḍtdpbmylvśṣsh]|ṅ|ñ|ṇ|n)$')
VOWEL_START = re.compile(r"^(?:[aāiīuūṛṝḷeo]|')")
# words the corpus gives the wrong lemma: (verse, form) -> lemma (pṛthak kṛtya: having made
# separate, from kṛ, not kṛt 'cut')
LEMMA_FIX = {('1.4', 'kṛtya'): 'kṛ'}
# the corpus's text, put right: typos (2.5 tanmatram, 19.5 turiyaṃ), a visarga it leaves out (4.3),
# and a compound it cuts in two (18.3)
CORRECT = {'2.5': [('tanmatram', 'tanmātram')], '4.3': [('saṅgati', 'saṅgatiḥ')],
           '18.3': [('jvālād agdhāntarātmanaḥ', 'jvālādagdhāntarātmanaḥ')], '19.5': [('turiyaṃ', 'turīyaṃ')]}


def iast(s):
    return s.replace('ﾱ', 'ḷ')                  # the corpus writes ḷ as a halfwidth sign


def printed_line(text):
    """the printed words of a half-verse (the corpus's text, words as it spaces them), in IAST"""
    words = []
    for f in iast(text).split():
        last = words[-1] if words else ''
        if last and ((CONSONANT_END.search(last) and VOWEL_START.match(f)) or last.endswith('r') or f.startswith("'")):
            words[-1] += f
        else:
            words.append(f)
    if words and words[-1].endswith('ṃ'):         # the end of a half-verse is a pause: -m, not -ṃ
        words[-1] = words[-1][:-1] + 'm'
    return words


def deva(s):
    return B.S.transliterate(s, B.S.IAST, B.S.DEVANAGARI)


def corpus_verses():
    """chapter -> [(speaker sentence or None, [half-verse sentences])]: a speaker line ("janaka
    uvāca") goes with the verse after it, whether the corpus counts it with that verse or alone"""
    out = {}
    for n, path in enumerate(FILES, 1):
        verses, cur_counter, speaker = [], None, None
        for s in B.dcs_file(path):
            if re.fullmatch(r'\S+ uvāca', s['text'].strip()):
                speaker = s
                continue
            if s.get('counter') != cur_counter:
                verses.append([speaker, []])
                cur_counter, speaker = s.get('counter'), None
            verses[-1][1].append(s)
        out[n] = verses
    return out


def page_text(path):
    d = json.load(open(path, encoding='utf-8'))['parse']['text']['*']
    d = re.sub(r'<style[^>]*>.*?</style>', '', d, flags=re.S)
    d = re.sub(r'<br\s*/?>', '\n', d)
    d = re.sub(r'</(p|div|h\d|li|dd|tr)>', '\n', d)
    t = html.unescape(re.sub(r'<[^>]+>', '', d))
    return [l.strip() for l in t.split('\n') if l.strip()]


def richards():
    """chapter -> {verse: English}, and the translator's notes"""
    out, ch, notes, where = collections.defaultdict(dict), 0, [], 'head'
    for l in page_text(os.path.join(CACHE, 'av', 'richards.json')):
        if l == '[edit]':
            continue
        if l == "Translator's Notes":
            where = 'notes'; continue
        if where == 'notes':
            if l.startswith('This work is a translation') or l.startswith('Original:'):
                break
            notes.append(l)
            continue
        m = re.fullmatch(r'Chapter ([IVXL]+)', l)
        if m:
            ch, where = ch + 1, 'text'; continue
        m = re.match(r'(\d+) (.+)', l)
        if where == 'text' and m:
            out[ch][int(m.group(1))] = m.group(2).strip()
    return out, notes


def wikisource_check(chapters):
    """the verses where Sanskrit Wikisource reads much otherwise than the corpus"""
    lines = page_text(os.path.join(CACHE, 'av', 'sanskrit.json'))
    ws, buf = {}, []
    for l in lines:
        if re.search(r'उवाच', l) and len(l) < 20:
            continue
        m = re.search(r'॥\s*([०-९]+)\s*-\s*([०-९]+)\s*॥', l)
        buf.append(re.sub(r'॥.*', '', l))
        if m:
            ws['%d.%d' % (int(m.group(1).translate(B.DEVA_DIGITS)), int(m.group(2).translate(B.DEVA_DIGITS)))] = ''.join(buf)
            buf = []
        elif not re.search(r'[।]$', l):
            buf = []
    report = []
    for ref, text in chapters.items():
        a = re.sub(r'[\s।॥ऽ]', '', ws.get(ref, ''))
        b = re.sub(r'[\s।॥ऽ]', '', text)
        r = difflib.SequenceMatcher(None, a, b, autojunk=False).ratio()
        if r < 0.9:
            report.append(f'{ref}: Wikisource reads {ws.get(ref, "(nothing)")!r} ({r:.2f})')
    return report


def title_of(speaker, en):
    """who speaks, and the first words of the translation (to the end of the first sentence)"""
    first = re.split(r'(?<=[.?!;])\s', en, maxsplit=1)[0].rstrip(';')
    if len(first) > 70:
        first = first[:70].rsplit(' ', 1)[0] + '...'
    return f'{speaker}: {first}' if speaker else first


def build(todo=False):
    hand = Y.load_words(WORDS) if os.path.exists(WORDS) else {}
    used, entries = Y.lemma_ids(FILES)
    corpus = corpus_verses()
    en, translator_notes = richards()
    report, todo_out, plan, check = [], [], {}, {}
    all_ids, all_sems = set(), set()
    for n in range(1, CHAPTERS + 1):
        if sorted(en[n]) != list(range(1, len(corpus[n]) + 1)):
            report.append(f'chapter {n}: the corpus has {len(corpus[n])} verses, Richards {sorted(en[n])}')
        for v, (speaker, halves) in enumerate(corpus[n], 1):
            ref = f'{n}.{v}'
            bad = [d for x in halves for d in Y.defects(x)]
            if ref in hand:
                sents, src = [hand[ref]], 'hand'
            elif not bad:
                sents, src = halves, 'dcs'
            else:
                sents, src = halves, 'dcs, defects'
                todo_out.append((ref, ' / '.join(x['text'] for x in halves), halves, bad))
            for x in ([speaker] if speaker else []) + sents:
                for t in x['tokens']:
                    for w in t['words']:
                        if (ref, w['unsandhied']) in LEMMA_FIX:
                            w['lemma'], w['lemma_id'] = LEMMA_FIX[(ref, w['unsandhied'])], ''
                            Y.resolve(w, used, entries)
                        if src == 'hand':
                            Y.resolve(w, used, entries)
                            if not w['lemma_id']:
                                report.append(f'{ref}: {w["lemma"]} is not in the dictionary')
                        all_ids.add(w['lemma_id'])
                        all_sems.update(y for y in w['sem'].split(',') if y)
            plan[ref] = (speaker, halves, sents, src)
    if todo:
        return todo_out
    meanings, senses = B.load_lookups(all_ids, all_sems)
    chapters, counts = [], collections.Counter()
    for n in range(1, CHAPTERS + 1):
        verses = []
        for v in range(1, len(corpus[n]) + 1):
            ref = f'{n}.{v}'
            speaker, halves, sents, src = plan[ref]
            counts[src] += 1
            raw = [h['text'].strip() for h in halves]
            for a, b in CORRECT.get(ref, []):
                if not any(a in t for t in raw):
                    report.append(f'{ref}: correction {a!r} no longer applies')
                raw = [t.replace(a, b) for t in raw]
            text = [' '.join(deva(w) for w in printed_line(t)) for t in raw]
            num = deva(str(v))
            lines = [t + ' ।' for t in text[:-1]] + [text[-1] + ' ॥ ' + num + ' ॥']
            who = SPEAKERS.get(speaker['tokens'][0]['words'][0]['lemma']) if speaker else None
            bv = {'v': v, 'deva': lines, 'speaker': deva(speaker['text'].strip()) + ' ।' if speaker else None}
            check[ref] = ''.join(text)
            all_sents = ([speaker] if speaker else []) + sents
            btoks, dtoks, of_btok, ratio = B.match_chapter([bv], all_sents)
            if ratio < 0.97:
                report.append(f'{ref}: words match the verse at {ratio:.2f} only')
            bt_index = {k: i for i, k in enumerate(btoks)}
            lines_out = []
            for li, toks in enumerate(bv['lines']):
                row = []
                for ti, t in enumerate(toks):
                    item = {'d': t['d']}
                    if not t['p']:
                        words = []
                        for d in of_btok.get(bt_index.get((0, li, ti)), []):
                            si, k = dtoks[d]
                            words += all_sents[si]['tokens'][k]['words']
                        item['w'] = [B.word_info(w, meanings, senses) for w in words]
                        item['p'] = [B.pada_deva(words, p) for p in B.pada_split(words)]
                        if not words:
                            report.append(f'{ref}: {t["d"]} has no words')
                    row.append(item)
                lines_out.append(row)
            verses.append({'v': v, 'speaker': bool(speaker), 'en_speaker': who + ':' if who else None,
                           'lines': lines_out, 'en': en[n].get(v, ''), 'en_range': None, 'notes': [], 'src': src})
        first_speaker = SPEAKERS.get(plan[f'{n}.1'][0]['tokens'][0]['words'][0]['lemma']) if plan[f'{n}.1'][0] else None
        chapters.append({'n': n, 'title': title_of(first_speaker, verses[0]['en']),
                         'name': ORDINALS[n - 1] + ' प्रकरणम्', 'verses': verses})
    report += wikisource_check(check)
    report.append(f'verses analysed by the corpus {counts["dcs"]}, by av_words.txt {counts["hand"]}, '
                  f'by the corpus with defects {counts["dcs, defects"]}')
    return chapters, translator_notes, report


if __name__ == '__main__':
    if '--todo' in sys.argv:
        items = build(todo=True)
        Y.show_todo(items)
        print(f'# {len(items)} verses to analyse', file=sys.stderr)
        sys.exit(0)
    chapters, notes, report = build()
    print('\n'.join(report))
    total = sum(len(c['verses']) for c in chapters)
    words = sum(1 for c in chapters for v in c['verses'] for row in v['lines'] for t in row if 'w' in t)
    empty = sum(1 for c in chapters for v in c['verses'] for row in v['lines'] for t in row if 'w' in t and not t['w'])
    print(f'{total} verses; printed words without words: {empty} of {words}')
    json.dump({'chapters': chapters, 'translator_notes': notes}, open(OUT, 'w', encoding='utf-8'),
              ensure_ascii=False, indent=0)
    print('wrote', OUT, os.path.getsize(OUT), 'bytes')
