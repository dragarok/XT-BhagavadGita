"""Offline test of the app (the Gita, the Yoga Sutras and the Ashtavakra Gita) under Lua 5.4 (lupa), against the
data section xtpack builds.

    python -I test_gita.py

The host is stood in for by stubs that behave like the device's:
- ctx.package:open_text over the very files xtpack packs (with its banks.tsv), with seek;
  SEEK_BROKEN makes seek fail, and every byte read is counted (the reader decrypts a package file
  from the top: 0.2 read up to 900 KB for one verse, 15 s on the device);
- ctx.storage (the app's folder on the SD card): whole files, plain names, at most 512 of them,
  each byte read counted; STORAGE_FULL makes writes fail; ctx:set_tick and on_tick, which unpack
  a book's bundle into storage the first time it is opened;
- ctx.budget:extend is counted (the slow steps ask for more time);
- every ctx call must be a method call, every frame starts with gg:clear, text goes at whole
  pixels; the draw commands of a screen are counted (the host draws about 1024).
"""
import hashlib, json, os, sys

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
  if #blob > 0x100000 then return nil, 'out_of_memory' end   -- the reader opens no file over 1 MB (kit/xtapp.py)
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
-- storage: the harness keeps the files in store; whole files, plain names (no / or spaces), 512
-- files at most, and a write checked up to 40 KB on the reader
STORAGE_FULL, sbytes, sreads, swrites, tick_ms = false, 0, 0, 0, nil
local function nfiles() local n = 0; for _ in pairs(store) do n = n + 1 end; return n end
ctx.storage = {}
function ctx.storage.read(self, name)
  assert(self == ctx.storage, 'storage:read must be a method call')
  local s = store[name]
  if s == nil then return nil, 'not_found' end
  sbytes, sreads = sbytes + #s, sreads + 1
  return s
end
function ctx.storage.write(self, name, data)
  assert(self == ctx.storage, 'storage:write must be a method call')
  assert(type(name) == 'string' and not name:find('[/ ]') and #name > 0, 'storage names are plain: ' .. tostring(name))
  assert(type(data) == 'string' and #data <= 40000, 'a storage file of ' .. #tostring(data) .. ' bytes')
  if STORAGE_FULL then return nil, 'quota' end
  if store[name] == nil and nfiles() >= 512 then return nil, 'quota' end
  store[name] = data
  swrites = swrites + 1
  return true
end
function ctx.storage.list(self) local t = {}; for k in pairs(store) do t[#t + 1] = k end; table.sort(t); return t end
function ctx.storage.remove(self, name) assert(self == ctx.storage); store[name] = nil; return true end
function ctx.storage.exists(self, name) assert(self == ctx.storage); return store[name] ~= nil end
function ctx.set_tick(self, ms) assert(self == ctx, 'set_tick must be a method call'); tick_ms = ms end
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


def install(g):
    """pump on_tick until the book being prepared is in storage: (ticks, most package bytes in a tick)"""
    assert screen(g) == 'install', screen(g)
    assert g.g.tick_ms and int(g.g.tick_ms) <= 100, g.g.tick_ms
    ticks, worst = 0, 0
    while g.api.inst() is not None:
        g.L.execute('bytes_read = 0')
        g.L.eval('function() on_tick(ctx) end')()
        worst = max(worst, int(g.g.bytes_read))
        ticks += 1
        assert ticks < 400, 'the install never ends'
        if ticks == 2:
            t = draw(g)
            assert any(x.startswith('Preparing the book: ') for x in t) and 'Cancel' in t, t
    assert int(g.g.tick_ms) >= 10000, 'ticks slow down when the book is in'
    return ticks, worst


def ready(g, b):
    """book b in storage (prepared through the library when it is not yet)"""
    if g.api.D.books[b].ready:
        return
    back = screen(g)
    g.api.with_book(b, g.L.eval('function() end'))
    if g.api.inst() is not None:
        install(g)
    g.api.S.screen = back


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


def bundle_files(blob):
    """a bundle's files: name -> text"""
    out, name, left, buf = {}, None, 0, []
    for line in blob.split('\n')[:-1]:
        if left == 0:
            assert line.startswith('\x01'), line[:40]
            name, n = line[1:].split('\t')
            left, buf = int(n), []
        else:
            buf.append(line); left -= 1
        if left == 0:
            out[name] = '\n'.join(buf) + '\n'
    assert left == 0
    return out


def book_parts(bid):
    """the package files of book bid's bundle, in order"""
    f = [l.split('\t') for l in BLOBS['books.txt'].split('\n') if l.startswith('B\t%s\t' % bid)][0]
    return f[14].split(',')


def book_bundle(bid):
    """book bid's whole bundle: its parts joined"""
    return ''.join(BLOBS[n] for n in book_parts(bid))


def check_data():
    """the package: books.txt, about.txt and a bundle per book (in parts the reader can open, each
    beginning at one of the book's files); a book's files are small"""
    names = sorted(BLOBS)
    packs = [n for n in names if n.startswith('pack-')]
    assert set(names) == {'banks.tsv', 'books.txt', 'about.txt'} | set(packs), names
    assert all(len(BLOBS[n]) <= 512 * 1024 for n in names), [(n, len(BLOBS[n])) for n in names if len(BLOBS[n]) > 512 * 1024]
    books = [l.split('\t') for l in BLOBS['books.txt'].split('\n') if l.startswith('B\t')]
    for f in books:
        parts = f[14].split(',')
        assert parts == (['pack-%s.txt' % f[1]] if len(parts) == 1 else
                         ['pack-%s-%d.txt' % (f[1], k + 1) for k in range(len(parts))]), (f[1], parts)
    assert sorted(n for f in books for n in f[14].split(',')) == packs
    assert len(book_parts('bg')) > 1, 'the Gita is over 1 MB: in parts, which the tests then read through'
    vmax, nfiles = 0, 0
    for f in books:
        parts = [bundle_files(BLOBS[n]) for n in f[14].split(',')]   # each part holds whole files
        files = bundle_files(book_bundle(f[1]))
        assert sum(len(p) for p in parts) == len(files), f[1]
        assert int(f[16]) == len(book_bundle(f[1])), f[1]
        assert f[15] == hashlib.sha1(book_bundle(f[1]).encode('latin-1')).hexdigest()[:12], f[1]
        assert all(len(t) <= 40_000 for t in files.values()), f[1]
        verse = [len(t) for n, t in files.items() if '-v' in n]
        vmax, nfiles = max(vmax, max(verse)), nfiles + len(files)
        assert f[1] + '-head.txt' in files and f[1] + '-g.txt' in files, f[1]
    assert nfiles < 480, nfiles                   # storage holds 512 files, config.txt among them
    return nfiles, vmax


LIB_Y, LIB_H = 62, 150          # the library's rows (main.lua: LIB_Y = TOP + 8)
COUNTS = [701, 195, 298, 18, 119, 64, 12, 113]   # the verses of the books, in library order
NBOOKS = len(COUNTS)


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

    # the library: four books a page, nothing read yet
    t = draw(g)
    assert screen(g) == 'library', screen(g)
    assert '1/2' in t and 'ईशोपनिषत्' in t and 'The Isha Upanishad' in t and '18 verses' in t, t
    assert 'श्रीमद्भगवद्गीता' in t and 'पातञ्जलयोगसूत्राणि' in t and 'अष्टावक्रगीता' in t, t
    assert 'The Bhagavad Gita' in t and 'The Yoga Sutras of Patanjali' in t and 'The Ashtavakra Gita' in t, t
    assert '18 chapters, 701 verses' in t and '4 padas, 195 sutras' in t and '20 chapters, 298 verses' in t, t
    assert 'Start Gita 1.1' in t, t
    assert g.commands() < 1024

    # the Gita, opened the first time, goes into storage: a part at each tick, with a progress screen
    g.tap(100, LIB_Y + 20)
    t = draw(g)
    assert screen(g) == 'install' and 'श्रीमद्भगवद्गीता' in t and 'Cancel' in t, t
    g.tap_label('Cancel')                        # Cancel leaves it unfinished, and it starts again
    assert screen(g) == 'library' and api.inst() is None and not api.D.books[1].ready
    assert 'bg-ok.txt' not in list(g.store.keys())
    g.tap(100, LIB_Y + 20)
    ticks, tick_bytes = install(g)
    assert ticks > 5 and tick_bytes <= 48_000 + 33_000, (ticks, tick_bytes)
    assert str(g.store['bg-ok.txt']) == [l.split('\t')[15] for l in BLOBS['books.txt'].split('\n') if l.startswith('B\tbg\t')][0]
    files = bundle_files(book_bundle('bg'))
    assert all(str(g.store[n]) == t for n, t in files.items()), 'the storage files are the bundle files'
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
    install(g)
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
    install(g)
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

    # the Upanishads, on the library's second page: the Mundaka in six parts cited by mundaka, khanda
    # and verse; the Isha and the Mandukya one chapter each, cited by verse alone; Hume's translation,
    # headings and notes
    for _ in range(6):
        if screen(g) != 'library':
            g.key('back')
    assert screen(g) == 'library'
    g.key('right')
    t = draw(g)
    assert int(api.S.lpage) == 2 and '2/2' in t, t
    for name in ('Katha', 'Mundaka', 'Mandukya', 'Shvetashvatara'):
        assert 'The %s Upanishad' % name in t, t
    assert '6 vallis, 119 verses' in t and '6 parts, 64 verses' in t and '12 sections' in t, t
    assert '6 chapters, 113 verses' in t and 'मुण्डकोपनिषत्' in t and 'श्वेताश्वतरोपनिषत्' in t, t
    g.tap(100, LIB_Y + LIB_H + 20)
    install(g)
    t = draw(g)
    assert screen(g) == 'home' and int(api.S.b) == 6, (screen(g), api.S.b)
    assert 'Mundaka Upanishad - Hume translation, padachheda' in t, t
    assert 'द्वितीयमुण्डके द्वितीयः खण्डः' in t and 'The pantheistic Brahma' in t, t
    api.open_verse(6, 4, 7, 1)
    t = draw(g)
    assert 'Mundaka Upanishad 2.2.7' in t and any('7 of 11' in x for x in t) and '॥ ७ ॥' in t, t
    api.S.page = 2
    assert any(x.startswith('He who is all-knowing') for x in draw(g)), draw(g)
    api.open_verse(6, 5, 1, 1)
    t = draw(g)
    assert 'Mundaka Upanishad 3.1.1' in t and 'सुपर्णा' in t and 'birds' in t and 'fig' in t, t
    g.key('back')
    t = draw(g)
    assert screen(g) == 'chapter' and 'Part 3.1' in t, t
    ready(g, 4)
    api.open_verse(4, 1, 17, 1)
    t = draw(g)
    assert 'Isha Upanishad 17' in t and any('17 of 18' in x for x in t) and 'ॐ' in t and '॥ १७ ॥' in t, t
    api.open_verse(4, 1, 1, 1)
    t = draw(g)
    assert 'ईशा' in t and 'by the Lord' in t and 'covet' in t, t
    assert any(x.startswith('By the Lord') for x in t), t
    api.open_word(1)
    t = draw(g)
    assert screen(g) == 'word' and 'noun, masculine instrumental singular' in t, t
    g.key('back')
    ready(g, 7)
    api.open_verse(7, 1, 7, 1)
    t = draw(g)
    assert 'Mandukya Upanishad 7' in t and any('7 of 12' in x for x in t) and 'a mass of' in t and 'cognition' in t, t
    ready(g, 5)
    api.open_verse(5, 4, 1, 1)
    g.key('back')
    t = draw(g)
    assert screen(g) == 'chapter' and 'Valli 4' in t and 'द्वितीयेऽध्याये प्रथमा वल्ली' in t, t
    api.cfg.notes = True
    api.open_verse(5, 1, 7, 1)
    seen = []
    for p in range(1, len(list(api.verse_pages().values())) + 1):
        api.S.page = p
        seen += draw(g)
    assert 'Katha Upanishad 1.7' in seen and any('A Vedic epithet of Yama' in x for x in seen), seen
    assert any('Warning on the neglect of a Brahman guest' in x for x in seen), seen
    api.cfg.notes = False
    api.open_verse(4, 1, 17, 1)
    for _ in range(4):
        if screen(g) != 'library':
            g.key('back')
    g.key('left')
    t = draw(g)
    assert screen(g) == 'library' and ('Continue Isha 17' in t or 'Isha 17' in t), t
    assert 'read up to 17' in ' '.join(t), t

    # every verse of every book opens and draws, with its first and last word, within the host's
    # limits; with notes on and the largest sizes, so the long verses take two pages
    api.cfg.notes = True
    api.cfg.size = 'large'
    api.cfg.dsize = 'large'
    worst_cmds, multi, worst_read, counts, reads = 0, 0, 0, [], 0
    for b in range(1, NBOOKS + 1):
        ready(g, b)
        chapters = every_verse(g, b)
        counts.append(sum(n for _c, n in chapters))
        for c, n in chapters:
            for v in range(1, n + 1):
                g.L.execute('bytes_read, sbytes, sreads = 0, 0, 0')
                assert api.open_verse(b, c, v, 1), (b, c, v, api.S.err)
                assert int(g.g.bytes_read) == 0, 'a verse is read from storage, never from the package'
                worst_read = max(worst_read, int(g.g.sbytes))
                reads += int(g.g.sreads)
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
    assert counts == COUNTS, counts
    assert worst_read <= 25_000, worst_read                  # one verse file, read whole
    assert reads < sum(COUNTS) // 8, reads                    # the next verse is mostly in the file read last
    assert worst_cmds < 1024, worst_cmds
    assert multi > 0, 'some verses in the largest sizes take two pages'

    # every word page of the Yoga Sutras and the Ashtavakra Gita has its words, each with its grammar
    # and meaning (the corpus lacks some verses: hand analyses), and reads little: a seek per entry
    # of the lexicon (the first page also reads gram.txt)
    empty, worst_word = [], 0
    for b in range(2, NBOOKS + 1):
        for c, n in every_verse(g, b):
            for v in range(1, n + 1):
                api.open_verse(b, c, v, 1)
                for k in range(1, int(api.D.verse.ntok) + 1):
                    tok = api.D.verse.toks[k]
                    if not list(tok.words.values()) or any(str(p.g) in ('', '?') or '?' in str(p.g) for p in tok.padas.values()):
                        empty.append((b, c, v, str(tok.printed)))
                    g.L.execute('sbytes = 0')
                    api.open_word(k)
                    worst_word = max(worst_word, int(g.g.sbytes))
                    if any(str(wd.gram) == '' or (str(wd.mean) == '' and str(wd.sense) == '') for wd in tok.words.values()):
                        empty.append((b, c, v, k, 'grammar or meaning'))
                    g.key('back')
    assert not empty, empty
    assert worst_word <= 70_000, worst_word                  # the lexicon files of its words (and the grammar labels)

    # the translation is never cut between two pages (unless it is longer than a page)
    for b, c, v in ((1, 11, 32), (1, 2, 2), (1, 18, 78), (2, 1, 2), (2, 2, 18), (2, 3, 56), (3, 1, 1), (3, 18, 100),
                    (4, 1, 8), (5, 1, 1), (6, 4, 7), (7, 1, 7), (8, 6, 23)):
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

    # a new version of a book (another stamp) goes into storage again, and the files the old one
    # had and the new one has not are removed; a host without seek unpacks it all the same
    g.store['av-ok.txt'] = 'old'
    g.store['av-v99.txt'] = 'V\tav\t99.1\n'
    g.L.execute('SEEK_BROKEN = true')
    g.restart()
    api = g.api
    g.tap(100, LIB_Y + 2 * LIB_H + 20)
    install(g)
    assert screen(g) == 'home' and 'av-v99.txt' not in list(g.store.keys())
    assert all(k in list(g.store.keys()) for k in bundle_files(book_bundle('av')))
    g.L.execute('SEEK_BROKEN = false')
    # a full card: the book is not prepared, the screen says why, and Back leaves it
    for k in [k for k in list(g.store.keys()) if str(k).startswith('ys-')]:
        del g.store[k]
    g.restart()
    api = g.api
    g.L.execute('STORAGE_FULL = true')
    g.tap(100, LIB_Y + LIB_H + 20)
    assert screen(g) == 'install'
    for _ in range(3):
        g.L.eval('function() on_tick(ctx) end')()
    t = draw(g)
    assert any('could not be put into storage' in x for x in t) and 'Back' in t, t
    g.key('back')
    assert screen(g) == 'library' and api.inst() is None
    g.L.execute('STORAGE_FULL = false')
    g.tap(100, LIB_Y + LIB_H + 20)
    install(g)
    assert screen(g) == 'home' and int(api.S.b) == 2
    g.tap(10, 30)                                # (the title: back to the library)
    t = draw(g)
    assert screen(g) == 'library'
    g.tap_label('Settings'); g.tap_label('About and sources')
    seen = []
    for _ in range(len(list(api.V.apages.values()))):
        seen += draw(g); g.key('right')
    assert any('Put into storage on this reader' in x for x in seen), seen[-6:]
    g.key('back'); g.key('back')

    # no undefined globals were read
    g.L.execute('''
      local allowed = { kit = true, on_draw = true, on_input = true, on_load = true, on_leave = true, on_tick = true,
                        __TEST = true }
      undef = {}
      setmetatable(_G, { __index = function(_, k) if not allowed[k] then undef[#undef + 1] = tostring(k) end end })
    ''')
    g.restart()
    draw(g)
    for b, c, v in ((1, 2, 2), (1, 13, 1), (2, 1, 2), (2, 4, 33), (3, 1, 1), (3, 18, 100), (4, 1, 17), (6, 4, 7),
                    (7, 1, 7), (8, 6, 23)):
        ready(g, b)
        g.api.open_verse(b, c, v, 1); draw(g); g.api.open_word(1); draw(g)
    g.key('back'); g.key('back'); g.key('back'); g.key('back')
    draw(g)
    g.tap_label('Settings'); g.tap_label('About and sources'); draw(g)
    undef = list(g.g.undef.values())
    assert not undef, undef

    print(f'books: {counts} verses open; worst screen {worst_cmds} draw commands; {multi} verses take more than a '
          f'page in the largest sizes; {nfiles} files in storage, verse files of at most {biggest} B; a verse reads at '
          f'most {worst_read} B from storage ({reads} reads for {sum(counts)} verses), a word page {worst_word} B')
    print('tests passed')


if __name__ == '__main__':
    main()
