"""Offline test of the app (the Gita, the Yoga Sutras and the Ashtavakra Gita) under Lua 5.4 (lupa), against the
data section xtpack builds.

    python -I test_gita.py

The host is stood in for by stubs that behave like the device's:
- ctx.package:open_text over the very files xtpack packs (with its banks.tsv), with seek;
  SEEK_BROKEN makes seek fail, to check the read-from-the-top fallback, and every byte read is
  counted (0.2 read up to 900 KB for one verse when seek failed: 15 s on the device);
- ctx.budget:extend is counted (the slow steps ask for more time);
- every ctx call must be a method call, every frame starts with gg:clear, text goes at whole
  pixels; the draw commands of a screen are counted (the host draws about 1024).
"""
import json, os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, 'kit'))
sys.path.insert(0, os.path.join(HERE, 'tools'))
from harness import Game          # noqa: E402
import xtpack                     # noqa: E402

BLOBS = {name: data.decode('latin-1') for name, data in xtpack.collect_data_files(HERE)}

STUBS = r'''
SEEK_BROKEN, bytes_read, extends = false, 0, 0
calls = {}
local base = gg
gg = setmetatable({}, { __index = function(_, k)
  calls[#calls + 1] = k
  local f = base[k]
  if k == 'text' then
    return function(self, x, y, s, o)
      assert(self == gg, 'gg:text must be a method call')
      assert(math.type(x) == 'integer' and math.type(y) == 'integer', 'text at a fractional place: ' .. tostring(x) .. ',' .. tostring(y))
      return f(self, x, y, s, o)
    end
  end
  return f
end })
ctx.package = {}
function ctx.package.open_text(self, name, opts)
  assert(self == ctx.package, 'open_text must be a method call')
  local blob = py_blob(name)
  if not blob then return nil, 'not_found' end
  local pos, r = 0, {}
  function r.seek(me, off)
    assert(me == r, 'seek must be a method call')
    if SEEK_BROKEN then error('seek not supported') end
    pos = off
  end
  function r.read_line(me)
    assert(me == r, 'read_line must be a method call')
    if pos >= #blob then return nil end
    local e = blob:find('\n', pos + 1, true)
    local line = blob:sub(pos + 1, (e or (#blob + 1)) - 1)
    bytes_read = bytes_read + #line + 1
    pos = e or #blob
    assert(not (opts and opts.max_line_bytes) or #line <= opts.max_line_bytes, 'line longer than max_line_bytes')
    return line
  end
  function r.close(me) assert(me == r) end
  return r
end
ctx.budget = { extend = function(self) assert(self == ctx.budget, 'budget:extend must be a method call'); extends = extends + 1 end }
ctx.fonts.size = function(self, n) assert(self == ctx.fonts); return ctx.fonts.medium end
'''


def py_blob(name):
    return BLOBS.get(name)


def new_game():
    def before(g):
        g.L.globals().py_blob = py_blob
        g.L.execute(STUBS)
    return Game(HERE, stubs='', encoding='latin-1', before_load=before)


def u(s):
    """a string the app drew (latin-1 in Python) as the UTF-8 text it is"""
    return s.encode('latin-1').decode('utf-8', 'replace')


def draw(g):
    g.L.execute('calls = {}')
    t = [u(x) for x in g.texts()]
    assert g.g.calls[1] == 'clear', 'every frame must start with gg:clear: the host keeps the last frame'
    assert not any(x.startswith('ERR') for x in t), [x for x in t if x.startswith('ERR')]
    return t


def screen(g):
    return str(g.api.S.screen)


def hold(g, x, y):
    g.L.eval('function(x, y) on_input(ctx, {type="pointer", phase="down", x=x, y=y}); '
             'on_input(ctx, {type="pointer", phase="hold", x=x, y=y}); '
             'on_input(ctx, {type="pointer", phase="up", gesture="long", x=x, y=y}) end')(x, y)


def swipe(g, gesture):
    g.L.eval('function(gs) on_input(ctx, {type="pointer", phase="up", gesture=gs, x=240, y=400}) end')(gesture)


def page_items(g, kind=None):
    items = list(g.api.verse_pages()[int(g.api.S.page)].values())
    return [it for it in items if kind is None or it.kind == kind]


def check_glosses():
    """the word-by-word glosses of a few verses, straight from tools/gloss.py"""
    from gloss import pada_gloss
    from write_data import groups
    src = json.load(open(os.path.join(HERE, 'sources', 'gita.json'), encoding='utf-8'))

    def glosses(c, v):
        out = {}
        for line in src['chapters'][c - 1]['verses'][v - 1]['lines']:
            for t in line:
                if 'w' in t:
                    for p, gr in zip(t['p'] or [t['d']], groups(t)):
                        out[p] = pada_gloss(gr)
        return out
    g = glosses(2, 12)
    assert (g['आसम्'], g['भविष्यामः'], g['जनाधिपाः']) == ('I was', 'we will be', 'kings'), g
    g = glosses(2, 2)
    assert (g['अर्जुन'], g['उवाच'], g['विषमे']) == ('O Arjuna', 'said', 'in crisis'), g
    g = glosses(2, 47)
    assert (g['फलेषु'], g['कर्म-फल-हेतुः'], g['ते'], g['अस्तु']) == ('in fruits', 'action-fruit-cause', 'your', 'let it be'), g
    g = glosses(18, 66)
    assert (g['मोक्षयिष्यामि'], g['शुचः'], g['सर्व-पापेभ्यः']) == ('I will liberate', 'grieve', 'from all-sins'), g
    g = glosses(2, 20)
    assert (g['हन्यमाने'], g['म्रियते']) == ('being slain', 'dies'), g


def check_ys_glosses():
    """the Yoga Sutras' glosses, with their own glossary on top of the Gita's"""
    import gloss
    from write_data import groups
    src = json.load(open(os.path.join(HERE, 'sources', 'ys.json'), encoding='utf-8'))
    gloss.use_glossary('glossary_ys.tsv')
    try:
        def glosses(c, v):
            out = {}
            for line in src['chapters'][c - 1]['verses'][v - 1]['lines']:
                for t in line:
                    if 'w' in t:
                        for p, gr in zip(t['p'] or [t['d']], groups(t)):
                            out[p] = gloss.pada_gloss(gr)
            return out
        g = glosses(1, 2)
        assert (g['योगः'], g['चित्त-वृत्ति-निरोधः']) == ('yoga', 'mind-modification-restraint'), g
        g = glosses(1, 16)
        assert (g['परम्'], g['पुरुष-ख्यातेः']) == ('higher', 'from Purusha-discernment'), g
        g = glosses(4, 12)
        assert g['अतीत-अनागतम्'] == 'past and future', g
        g = glosses(1, 41)
        assert g['ग्रहीतृ-ग्रहण-ग्राह्येषु'] == 'in knower, knowing, known', g
        n = sum(len(v['lines']) for c in src['chapters'] for v in c['verses'])
        missing = [(c['n'], v['v'], t['d']) for c in src['chapters'] for v in c['verses'] for line in v['lines']
                   for t in line if 'w' in t and not t['w']]
        assert sum(len(c['verses']) for c in src['chapters']) == 195 and n and not missing, missing
    finally:
        gloss.use_glossary(None)


def check_av_glosses():
    """the Ashtavakra Gita's glosses: its own glossary, whole compounds, the corpus put right"""
    import gloss
    from write_data import groups
    src = json.load(open(os.path.join(HERE, 'sources', 'av.json'), encoding='utf-8'))
    gloss.use_glossary('glossary_av.tsv')
    try:
        def glosses(c, v):
            out = {}
            for line in src['chapters'][c - 1]['verses'][v - 1]['lines']:
                for t in line:
                    if 'w' in t:
                        for p, gr in zip(t['p'] or [t['d']], groups(t)):
                            out[p] = gloss.pada_gloss(gr)
            return out
        g = glosses(1, 1)
        assert (g['जनकः'], g['कथम्'], g['मुक्तिः'], g['ब्रूहि']) == ('Janaka', 'how', 'liberation', 'tell!'), g
        g = glosses(1, 2)
        assert (g['चेत्'], g['तात']) == ('if', 'O dear son'), g
        g = glosses(1, 6)
        assert (g['धर्म-अधर्मौ'], g['कर्तासि']) == ('right and wrong', 'you are the doer'), g
        g = glosses(1, 8)
        assert g['अहम्मान-महा-कृष्ण-अहि-दंशितः'] == 'bitten by the great black snake of ego', g
        g = glosses(1, 9)
        assert g['वीत-शोकः'] == 'free of grief', g
        g = glosses(15, 8)
        assert g['त्वम्'] == 'you', g                     # the corpus has the suffix -tva here
        g = glosses(18, 27)
        assert g['श्रान्तः'] == 'tired', g
        words = [t for c in src['chapters'] for v in c['verses'] for line in v['lines'] for t in line if 'w' in t]
        assert sum(len(c['verses']) for c in src['chapters']) == 298 and all(t['w'] for t in words)
        assert not any('\uffb1' in w['iast'] + w['lemma'] for t in words for w in t['w'])   # the corpus's ḷ
    finally:
        gloss.use_glossary(None)


def check_data():
    sizes = {n: len(b.encode('latin-1')) for n, b in BLOBS.items()}
    verse_files = [n for n in sizes if n.startswith('v')]
    lex_files = [n for n in sizes if n.startswith('x')]
    assert len(sizes) <= 128 and len(verse_files) >= 90 and lex_files and 'gram.txt' in sizes, len(sizes)
    assert max(sizes[n] for n in verse_files) <= 22_000, max(sizes[n] for n in verse_files)
    assert max(sizes[n] for n in lex_files) <= 16_000, max(sizes[n] for n in lex_files)
    return len(verse_files), max(sizes[n] for n in verse_files)


LIB_Y, LIB_H = 62, 150          # the library's rows (main.lua: LIB_Y = TOP + 8)


def every_verse(g, b):
    """(chapter, verses) of book b"""
    bk = g.api.D.books[b]
    return [(int(bk.chapters[c].n), int(bk.chapters[c].count)) for c in range(1, len(list(bk.chapters.values())) + 1)]


def main():
    check_glosses()
    check_ys_glosses()
    check_av_glosses()
    nfiles, biggest = check_data()
    g = new_game()
    api = g.api

    # the library: the three books, nothing read yet
    t = draw(g)
    assert screen(g) == 'library', screen(g)
    assert 'श्रीमद्भगवद्गीता' in t and 'पातञ्जलयोगसूत्राणि' in t and 'अष्टावक्रगीता' in t, t
    assert 'The Bhagavad Gita' in t and 'The Yoga Sutras of Patanjali' in t and 'The Ashtavakra Gita' in t, t
    assert '18 chapters, 701 verses' in t and '4 padas, 195 sutras' in t and '20 chapters, 298 verses' in t, t
    assert 'Start Gita 1.1' in t, t
    assert g.commands() < 1024

    # the Gita's home: 18 chapters
    g.tap(100, LIB_Y + 20)
    t = draw(g)
    assert screen(g) == 'home', screen(g)
    assert 'श्रीमद्भगवद्गीता' in t and 'Bhagavad Gita - Besant translation, padachheda' in t, t
    assert 'The Despondency of Arjuna' in t and 'The Yoga of Liberation by Renunciation' in t, t
    assert 'Start at 1.1' in t and 'Books' in t, t
    assert g.commands() < 1024

    # chapter 2, then verse 12
    g.tap(100, 112 + 34 + 10)
    t = draw(g)
    assert screen(g) == 'chapter' and 'Chapter 2' in t and 'साङ्ख्ययोगः' in t and '72 verses' in t, t
    g.tap_label('12')
    t = draw(g)
    assert screen(g) == 'verse' and 'Bhagavad Gita 2.12' in t, t
    assert 'त्वेवाहं' in t and '॥ १२ ॥' in t, t                     # the shloka
    assert 'आसम्' in t and 'I was' in t and 'we will be' in t, t     # the padachheda and its meanings
    assert any(x.startswith('Nor at any time verily was I not') for x in t), t
    assert g.commands() < 1024

    # a long press on the second printed word of the shloka (त्वेवाहं): tu + eva + aham
    row = page_items(g, 'deva')[0]
    unit = [x for x in row.units.values() if x.k == 2][0]
    hold(g, int(unit.x) + int(unit.w) // 2, int(row.y) + int(row.h) // 2)
    t = draw(g)
    assert screen(g) == 'word' and int(api.S.tok) == 2, (screen(g), api.S.tok)
    assert 'त्वेवाहं' in t and 'तु' in t and 'अहम्  (मद्)' in t, t
    assert 'pronoun, nominative singular' in t and 'particle' in t, t
    assert any('I; we' in x for x in t), t
    g.tap_label('Word >')
    t = draw(g)
    assert int(api.S.tok) == 3 and any('ever' in x for x in t), t
    g.key('back')
    draw(g)
    assert screen(g) == 'verse'

    # a long press on every word of the padachheda, or on its meaning under it, finds its word
    pada_rows = page_items(g, 'pada')
    assert pada_rows, 'the padachheda is on the first page'
    for row in pada_rows:
        for unit in row.units.values():
            for y in (int(row.y) + 6, int(row.y) + int(row.h) - 10):      # the word, its meaning
                hold(g, int(unit.x) + int(unit.w) // 2, y)
                assert screen(g) == 'word' and int(api.S.tok) == int(unit.k), (unit.s, y, api.S.tok)
                g.key('back')
    assert screen(g) == 'verse'

    # the padachheda switch
    g.tap_label('Pada: on')
    t = draw(g)
    assert 'Pada: off' in t and 'I was' not in t and 'आसम्' not in t, t
    g.tap_label('Pada: off')
    t = draw(g)
    assert 'I was' in t

    # side keys and swipes: 2.72 -> 3.1 and back; the Gita's last verse stays in the Gita
    api.open_verse(1, 2, 72, 1)
    for _ in range(4):
        if int(api.S.c) == 3:
            break
        g.key('right')
    assert (int(api.S.c), int(api.S.v)) == (3, 1), (api.S.c, api.S.v)
    swipe(g, 'swipe_right')
    assert (int(api.S.c), int(api.S.v)) == (2, 72), (api.S.c, api.S.v)
    swipe(g, 'swipe_left')
    draw(g)
    api.open_verse(1, 18, 78, 1)
    for _ in range(4):
        g.key('right')
    assert (int(api.S.b), int(api.S.c), int(api.S.v)) == (1, 18, 78), (api.S.b, api.S.c, api.S.v)

    # Back goes up: verse -> chapter -> book -> library; Back on the library leaves the app
    api.open_verse(1, 2, 12, 1)
    for want in ('chapter', 'home', 'library'):
        g.key('back')
        assert screen(g) == want, (want, screen(g))
    g.advance(1000)
    assert g.L.eval('function() return on_input(ctx, {type="key", key="back"}) end')() is False

    # the device sends a press of Back as two events, down and up, and leaves the app when the up
    # is passed on (on_input returns false). The up that follows the press which brought you to the
    # library must not leave (in 0.1.1 it did); a new press there must, up included (0.3.0 swallowed it)
    press = g.L.eval('function(ph) return on_input(ctx, {type="key", key="back", phase=ph}) end')
    api.open_verse(1, 3, 1, 1)                   # the last verse read stays 3.1
    for want in ('chapter', 'home', 'library'):
        g.advance(1000)
        assert press('down') is True and screen(g) == want, (want, screen(g))
        assert press('up') is True and screen(g) == want, (want, screen(g))
    g.advance(1000)
    assert press('down') is False, 'a new press of Back on the library is passed on'
    assert press('up') is False, 'and so is its release: the reader leaves on the release'
    g.advance(1000)
    g.tap(100, LIB_Y + 20)                       # the app is still usable if the host stays
    assert screen(g) == 'home'
    g.advance(1000)
    assert press('down') is True and press('up') is True and screen(g) == 'library'
    g.tap(100, LIB_Y + 20)
    g.tap_label('Books')                         # and the book's home has a way back on screen
    assert screen(g) == 'library'

    # the Yoga Sutras: four padas, Vivekananda's translation and commentary
    t = draw(g)
    assert 'Continue Gita 3.1' in t and 'read up to 3.1' in ' '.join(t), t
    g.tap(100, LIB_Y + LIB_H + 20)
    t = draw(g)
    assert screen(g) == 'home' and int(api.S.b) == 2, (screen(g), api.S.b)
    assert 'पातञ्जलयोगसूत्राणि' in t and 'Yoga Sutra - Vivekananda translation, padachheda' in t, t
    assert 'Concentration: Its Spiritual Uses' in t and 'समाधिपादः' in t and 'कैवल्यपादः' in t, t
    assert 'Start at 1.1' in t, t
    g.tap(100, 112 + 10)
    t = draw(g)
    assert screen(g) == 'chapter' and 'Pada 1' in t and '51 sutras' in t, t
    g.tap_label('2')
    t = draw(g)
    assert screen(g) == 'verse' and 'Yoga Sutra 1.2' in t and '2 of 51' in ' '.join(t), t
    assert 'योगश्चित्तवृत्तिनिरोधः' in t and '॥ २ ॥' in t, t
    assert 'चित्त-वृत्ति-निरोधः' in t and 'mind-modification-restraint' in t, t
    assert any(x.startswith('Yoga is restraining the mind-stuff') for x in t), t
    every = [it.s for pg in api.verse_pages().values() for it in pg.values() if it.kind == 'text']
    assert any(str(x).startswith('A good deal of explanation is necessary here.') for x in every), every[:5]
    row = page_items(g, 'deva')[0]
    unit = [x for x in row.units.values() if x.k == 1][0]
    hold(g, int(unit.x) + int(unit.w) // 2, int(row.y) + int(row.h) // 2)
    t = draw(g)
    assert screen(g) == 'word' and 'चित्त' in t and 'निरोध' in ' '.join(t), t
    g.key('back')
    api.open_verse(2, 1, 51, 1)                  # Next at the end of a pada goes on to the next
    while int(api.S.c) == 1:
        g.key('right')
    assert (int(api.S.c), int(api.S.v)) == (2, 1), (api.S.c, api.S.v)
    api.open_verse(2, 4, 33, 1)                  # and stops at the end of the book
    for _ in range(12):
        g.key('right')
    assert (int(api.S.b), int(api.S.c), int(api.S.v)) == (2, 4, 33), (api.S.b, api.S.c, api.S.v)
    api.open_verse(2, 1, 2, 1)
    g.key('back'); g.key('back'); g.key('back')
    t = draw(g)
    assert screen(g) == 'library' and 'Continue Sutras 1.2' in t, t

    # settings are kept, and each book's last verse
    g.tap_label('Settings')
    draw(g)
    g.tap_label('Notes and commentary: on')
    g.tap_label('English text size: medium')
    g.tap_label('Devanagari size: medium')
    t = draw(g)
    assert 'Notes and commentary: off' in t and 'English text size: large' in t and 'Devanagari size: large' in t, t
    assert 'Padachheda and meanings: on' in t, t
    g.tap_label('About and sources')
    t = draw(g)
    apages = len(list(api.V.apages.values()))
    seen = []
    for _ in range(apages):
        seen += draw(g)
        g.key('right')
    seen = ' '.join(seen)
    assert 'Annie Besant' in seen and 'Vivekananda' in seen and 'CC BY 4.0' in seen and 'no Wi-Fi' in seen, seen
    g.key('back')
    assert screen(g) == 'settings'
    g.key('back')
    assert screen(g) == 'library'
    store = str(g.store['config.txt'])
    for want in ('notes=0', 'size=large', 'dsize=large', 'book=ys', 'last_bg=3.1', 'last_ys=1.2'):
        assert want in store, (want, store)
    g.L.eval('function() on_leave() end')()
    g.restart()
    api = g.api
    t = draw(g)
    assert 'Continue Sutras 1.2' in t, t
    g.tap_label('Continue Sutras 1.2')
    draw(g)
    assert (screen(g), int(api.S.b), int(api.S.c), int(api.S.v)) == ('verse', 2, 1, 2)
    assert int(g.g.extends) > 0, 'the slow steps ask the host for more time'

    # 0.3's config (the Gita alone, last=) is read on
    g.store['config.txt'] = 'pada=1\nen=1\nnotes=1\nsize=medium\ndsize=medium\nlast=7.4\n'
    g.restart()
    api = g.api
    t = draw(g)
    assert 'Continue Gita 7.4' in t, t
    g.tap_label('Continue Gita 7.4')
    assert (screen(g), int(api.S.b), int(api.S.c), int(api.S.v)) == ('verse', 1, 7, 4)

    # the Ashtavakra Gita: 20 chapters on its home, 100 verses in chapter 18, Janaka and Ashtavakra
    for _ in range(4):
        g.key('back')
    assert screen(g) == 'library'
    g.tap(100, LIB_Y + 2 * LIB_H + 20)
    t = draw(g)
    assert screen(g) == 'home' and int(api.S.b) == 3, (screen(g), api.S.b)
    assert 'Ashtavakra Gita - Richards translation, padachheda' in t, t
    assert any(x.startswith('Janaka: How is knowledge') for x in t) and '20' in t and '100' in t, t
    rh = (744 - 4 - 112) // 20                   # main.lua: home_rows, 20 rows that fit
    g.tap(100, 112 + 19 * rh + rh // 2)
    t = draw(g)
    assert screen(g) == 'chapter' and 'Chapter 20' in t, t
    g.key('back')
    g.tap(100, 112 + 17 * rh + rh // 2)
    t = draw(g)
    assert screen(g) == 'chapter' and 'Chapter 18' in t and '100 verses' in t and 'अष्टादशं प्रकरणम्' in t, t
    assert g.commands() < 1024
    g.tap_label('100')                           # the last button of the longest chapter is on screen
    t = draw(g)
    assert screen(g) == 'verse' and 'Ashtavakra Gita 18.100' in t and '॥ १०० ॥' in t, t
    assert 'उपशान्त-धीः' in t and 'calm in mind' in t, t
    assert any(x.startswith('A man at peace does not run off') for x in t), t
    api.open_verse(3, 1, 1, 1)
    t = draw(g)
    assert 'जनक' in t and 'उवाच' in t and 'ज्ञानमवाप्नोति' in t and '॥ १ ॥' in t, t
    assert 'Janaka:' in t and any(x.startswith('How is knowledge to be acquired?') for x in t), t
    api.open_word(1)
    t = draw(g)
    assert screen(g) == 'word' and 'जनकः  (जनक)' in t and 'noun, masculine nominative singular' in t, t
    assert any(x.startswith('Janaka - ') for x in t), t
    g.key('back')
    # labels too long for their button get a shorter form, never a cut one
    api.open_verse(3, 18, 100, 1)
    g.key('back'); g.key('back')
    t = draw(g)
    assert screen(g) == 'home' and ('Continue 18.100' in t or 'Read 18.100' in t), t
    g.key('back')
    t = draw(g)
    assert 'Continue Ashtavakra 18.100' in t or 'Ashtavakra 18.100' in t, t
    assert 'read up to 18.100' in ' '.join(t), t
    g.tap_label([x for x in t if x.endswith('Ashtavakra 18.100')][0])
    assert (screen(g), int(api.S.b), int(api.S.c), int(api.S.v)) == ('verse', 3, 18, 100)

    # every verse of every book opens and draws, with its first and last word, within the host's
    # limits; with notes on and the largest sizes, so the long verses take two pages
    api.cfg.notes = True
    api.cfg.size = 'large'
    api.cfg.dsize = 'large'
    worst_cmds, multi, worst_read, counts = 0, 0, 0, []
    for b in (1, 2, 3):
        chapters = every_verse(g, b)
        counts.append(sum(n for _c, n in chapters))
        for c, n in chapters:
            for v in range(1, n + 1):
                g.L.execute('bytes_read = 0')
                assert api.open_verse(b, c, v, 1), (b, c, v, api.S.err)
                worst_read = max(worst_read, int(g.g.bytes_read))
                npages = len(list(api.verse_pages().values()))
                multi += npages > 1
                for p in range(1, npages + 1):
                    api.S.page = p
                    draw(g)
                    worst_cmds = max(worst_cmds, g.commands())
                ntok = int(api.D.verse.ntok)
                assert ntok > 0, (b, c, v)
                for k in sorted({1, ntok}):
                    api.open_word(k)
                    assert screen(g) == 'word', (b, c, v, k, api.S.err)
                    draw(g)
                    worst_cmds = max(worst_cmds, g.commands())
    assert counts == [701, 195, 298], counts
    assert worst_cmds < 1024, worst_cmds
    assert multi > 0, 'some verses in the largest sizes take two pages'

    # every word page of the Yoga Sutras and the Ashtavakra Gita has its words, each with its grammar
    # and meaning (the corpus lacks some verses: hand analyses), and reads little: a seek per entry
    # of the lexicon (the first page also reads gram.txt)
    empty, worst_word = [], 0
    for b in (2, 3):
        for c, n in every_verse(g, b):
            for v in range(1, n + 1):
                api.open_verse(b, c, v, 1)
                for k in range(1, int(api.D.verse.ntok) + 1):
                    tok = api.D.verse.toks[k]
                    if not list(tok.words.values()) or any(str(p.g) in ('', '?') or '?' in str(p.g) for p in tok.padas.values()):
                        empty.append((b, c, v, str(tok.printed)))
                    g.L.execute('bytes_read = 0')
                    api.open_word(k)
                    worst_word = max(worst_word, int(g.g.bytes_read))
                    if any(str(wd.gram) == '' or (str(wd.mean) == '' and str(wd.sense) == '') for wd in tok.words.values()):
                        empty.append((b, c, v, k, 'grammar or meaning'))
                    g.key('back')
    assert not empty, empty
    assert worst_word <= 16_000, worst_word

    # the translation is never cut between two pages (unless it is longer than a page)
    for b, c, v in ((1, 11, 32), (1, 2, 2), (1, 18, 78), (2, 1, 2), (2, 2, 18), (2, 3, 56), (3, 1, 1), (3, 18, 100)):
        api.open_verse(b, c, v, 1)
        pages = [list(pg.values()) for pg in api.verse_pages().values()]
        where = {i for i, pg in enumerate(pages) for it in pg if it.kind == 'text' and it.block == 'en'}
        assert len(where) == 1, (b, c, v, where)

    # paging: Next goes through the pages of a verse, then to the next verse
    api.open_verse(2, 1, 2, 1)
    assert len(list(api.verse_pages().values())) > 1, 'a sutra with its commentary takes pages'
    t = draw(g)
    assert any(x.startswith('1/') for x in t), t
    g.key('right')
    assert (int(api.S.c), int(api.S.v), int(api.S.page)) == (1, 2, 2), (api.S.c, api.S.v, api.S.page)
    g.key('left')
    assert int(api.S.page) == 1

    # a host without seek: the files are read from the top, and that stays small
    g.L.execute('SEEK_BROKEN = true')
    worst_noseek, worst_word_noseek = 0, 0
    for b in (1, 2, 3):
        for c, n in every_verse(g, b):
            for v in range(1, n + 1):
                g.L.execute('bytes_read = 0')
                assert api.open_verse(b, c, v, 1), (b, c, v)
                worst_noseek = max(worst_noseek, int(g.g.bytes_read))
                if b == 3:
                    for k in range(1, int(api.D.verse.ntok) + 1):
                        g.L.execute('bytes_read = 0')
                        api.open_word(k)
                        assert screen(g) == 'word'
                        assert all(str(wd.gram) != '' for wd in api.D.verse.toks[k].words.values()), (c, v, k)
                        worst_word_noseek = max(worst_word_noseek, int(g.g.bytes_read))
                        g.key('back')
    api.open_word(int(api.D.verse.ntok))
    draw(g)
    assert screen(g) == 'word'
    assert worst_noseek <= 22_000 + 14_000, worst_noseek        # a verse file + the index file
    assert worst_word_noseek <= 80_000, worst_word_noseek       # one pass over each lexicon file it needs
    g.L.execute('SEEK_BROKEN = false')

    # no undefined globals were read
    g.L.execute('''
      local allowed = { kit = true, on_draw = true, on_input = true, on_load = true, on_leave = true, __TEST = true }
      undef = {}
      setmetatable(_G, { __index = function(_, k) if not allowed[k] then undef[#undef + 1] = tostring(k) end end })
    ''')
    g.restart()
    draw(g)
    for b, c, v in ((1, 2, 2), (1, 13, 1), (2, 1, 2), (2, 4, 33), (3, 1, 1), (3, 18, 100)):
        g.api.open_verse(b, c, v, 1); draw(g); g.api.open_word(1); draw(g)
    g.key('back'); g.key('back'); g.key('back'); g.key('back')
    draw(g)
    g.tap_label('Settings'); g.tap_label('About and sources'); draw(g)
    undef = list(g.g.undef.values())
    assert not undef, undef

    print(f'books: {counts[0]} Gita verses, {counts[1]} sutras and {counts[2]} Ashtavakra verses open; worst screen '
          f'{worst_cmds} draw commands; {multi} verses take more than a page in the largest sizes; {nfiles} verse files '
          f'of at most {biggest} B; a verse reads at most {worst_read} B ({worst_noseek} B without seek), a word page '
          f'{worst_word} B ({worst_word_noseek} B without seek)')
    print('tests passed')


if __name__ == '__main__':
    main()
