-- A Sanskrit library for the X4 Pro (XT Licorice, API 2.18), offline: the Bhagavad Gita, the
-- Yoga Sutras of Patanjali, the Ashtavakra Gita and five Upanishads so far, every book read the
-- same way.
--
-- A verse shows the Sanskrit in Devanagari, its padachheda with a short English meaning under
-- every word (on or off), the translation, and the translator's notes or commentary. A long press
-- on a word of the verse (or of its padachheda) opens that word's page: the words it is made of,
-- each with its base form, grammar and dictionary meanings.
--
-- The Devanagari is text, drawn by the reader with the .ttf picked in Ink App settings (kit.font
-- with a pixel size): with Tiro Devanagari Hindi the reader joins the letters correctly. The app
-- lays out every word itself, so it knows where each one is for the long press.
--
-- Data (tools/write_data.py says more). Every book is its own set of files, and only the open book
-- is read. The package (data/, ctx.package:open_text) has books.txt (a B line per book), about.txt
-- and a bundle per book (pack-<id>.txt; the reader cannot open a package file over 1 MB, so a big
-- bundle comes in parts, pack-<id>-1.txt, pack-<id>-2.txt, ..., read in turn). The first time a
-- book is opened, its bundle is unpacked into the app's storage folder on the SD card (ctx.storage,
-- XTApps/<app id>/files/), a slice at a tick behind a progress screen, and the book's stamp goes
-- into <id>-ok.txt; after that the book
-- is read from storage, where a file is read whole and fast (package files are decrypted from the
-- top: a deep read in a big one took 15 s). A book's files:
--   <id>-head.txt  its chapters (C lines), the first verse of each verse file (F), the first
--                  entry of each lexicon file (X)
--   <id>-vNN.txt   about 24 KB of verses: the first line has their byte offsets; a V line per
--                  verse, then one T line per printed word
--   <id>-g.txt     the grammar labels, which the words give by number
--   <id>-xNN.txt   the lexicon (base form and dictionary meaning), which the words give by number;
--                  the first line has the entries' byte offsets
-- The slow work (reading a verse, laying it out) runs when a verse is opened, not while drawing,
-- and asks the host for more time (ctx.budget:extend): a callback gets about one second.
-- Every ctx.* function is a method: colon calls everywhere.

local W, H = 480, 800
local M = 12                          -- side margin
local CW = W - 2 * M                  -- content width
local TOP, BAR_Y = 54, 744            -- content between the title bar and the button bar
local CFG_FILE = 'config.txt'
local SIZES = { 'small', 'medium', 'large' }
-- Devanagari pixel sizes: shloka, padachheda, a word on its page, the word page's heading
local DEVA = { small = { 24, 20, 26, 28 }, medium = { 28, 24, 30, 32 }, large = { 32, 28, 34, 36 } }
local UNIT_GAP = 16                   -- between the words of the padachheda

-- cfg.last: the verse last read in each book, by book id; cfg.book: the book last read
local cfg = { pada = true, en = true, notes = true, size = 'medium', dsize = 'medium', book = '', last = {}, prep = {} }
local S = { screen = 'library', back_to = 'library', b = 1, c = 1, v = 1, page = 1, tok = 1, wpage = 1, apage = 1,
            lpage = 1, err = nil, held = false, leaving = false }
local D = { books = {}, about = nil, verse = nil, grams = {} }
local V = {}                          -- the pages of the verse (V.pages), word (V.wpages) and About (V.apages)
local FONTS = {}                      -- fonts by name or pixel size (opening a .ttf size is slow)

------------------------------------------------------------------ helpers

local function refresh() pcall(function() ctx:invalidate() end) end
local function more_time() pcall(function() ctx.budget:extend() end) end
local function font(name)
  local f = FONTS[name]
  if f == nil then f = kit.font(name) or false; FONTS[name] = f end
  return f or nil
end
local function width(name, s) return kit.width(font(name), s) end
local function lh(name) return kit.line_h(name) end
-- a Devanagari line: room above and below for the vowel signs (kept: asking the font is slow)
local DLH = {}
local function dlh(p)
  local v = DLH[p]
  if not v then
    local f = font(p)
    local ok, h = pcall(function() return tonumber(f.line_height) end)
    v = math.max((ok and h) or (p * 5 // 4), p * 3 // 2)
    DLH[p] = v
  end
  return v
end
local function split(s, sep)
  local out = {}
  if s == nil or s == '' then return out end
  for part in (s .. sep):gmatch('(.-)' .. sep) do out[#out + 1] = part end
  return out
end
local function bool(s) return s == '1' or s == 'true' end
local function px(i) return DEVA[cfg.dsize][i] end

local function load_cfg()
  local t = kit.kv(kit.read(CFG_FILE))
  if t.pada then cfg.pada = bool(t.pada) end
  if t.en then cfg.en = bool(t.en) end
  if t.notes then cfg.notes = bool(t.notes) end
  if DEVA[t.size or ''] then cfg.size = t.size end
  if DEVA[t.dsize or ''] then cfg.dsize = t.dsize end
  if t.book and t.book:match('^%w+$') then cfg.book = t.book end
  for k, v in pairs(t) do
    local id = k:match('^last_(%w+)$')
    if id and v:match('^%d+%.%d+$') then cfg.last[id] = v end
    local pid = k:match('^prep_(%w+)$')
    if pid and v:match('^%d+ %d+$') then cfg.prep[pid] = v end
  end
  -- 0.3 read the Gita alone, and kept its last verse as last=
  if not cfg.last.bg and t.last and t.last:match('^%d+%.%d+$') then
    cfg.last.bg = t.last
    if cfg.book == '' then cfg.book = 'bg' end
  end
end
local function save_cfg()
  local out = { string.format('pada=%s\nen=%s\nnotes=%s\nsize=%s\ndsize=%s\nbook=%s\n', cfg.pada and '1' or '0',
    cfg.en and '1' or '0', cfg.notes and '1' or '0', cfg.size, cfg.dsize, cfg.book) }
  local ids = {}
  for id in pairs(cfg.last) do ids[#ids + 1] = id end
  table.sort(ids)
  for _i, id in ipairs(ids) do out[#out + 1] = 'last_' .. id .. '=' .. cfg.last[id] .. '\n' end
  for id, v in pairs(cfg.prep) do out[#out + 1] = 'prep_' .. id .. '=' .. v .. '\n' end
  kit.write(CFG_FILE, table.concat(out))
end

------------------------------------------------------------------ data

local function open_text(name)
  local pk = ctx.package
  if not pk then return nil end
  local ok, r = pcall(function() return pk:open_text(name, { max_bytes = 2000000, max_line_bytes = 32768 }) end)
  if ok and r ~= nil and type(r) ~= 'string' then return r end
  return nil
end
local function close(r) if r then pcall(function() r:close() end) end end

-- every line of a (small) package file
local function package_lines(name, fn)
  local r = open_text(name)
  if not r then return false end
  pcall(function()
    while true do
      local l = r:read_line()
      if l == nil then break end
      fn(l)
    end
  end)
  close(r)
  return true
end

-- storage: whole files
local function sread(name)
  local ok, s = pcall(function() return ctx.storage:read(name) end)
  if ok and type(s) == 'string' then return s end
  return nil
end
local function swrite(name, s)
  local ok, r, why = pcall(function() return ctx.storage:write(name, s) end)
  if not ok then return false, tostring(r) end
  if r == false or (r == nil and why ~= nil) then return false, tostring(why or 'not saved') end
  return true
end

-- the storage files read lately, and their offset lines: the verse files (two: paging back over a
-- file's start stays quick) and the lexicon files (a word page needs a few), kept apart so that
-- word pages do not push the verses out
local CACHE = { v = { keep = 2 }, x = { keep = 5 } }
local function cache_clear() CACHE.v, CACHE.x = { keep = 2 }, { keep = 5 } end
local function sfile(name, kind)
  local c = CACHE[kind]
  local e = c[name]
  if e then return e.s end
  local s = sread(name)
  if not s then return nil end
  c[#c + 1] = name
  c[name] = { s = s }
  if #c > c.keep then c[table.remove(c, 1)] = nil end
  return s
end
local function offsets(name, kind)
  local e = CACHE[kind][name]
  if not e.o then
    e.o = {}
    for x in (e.s:match('^[^\n]*') or ''):gmatch('%d+') do e.o[#e.o + 1] = tonumber(x) end
  end
  return e.o
end
-- the line at byte offset off of s, and the more(first) lines after it
local function lines_at(s, off, more)
  local out, pos = {}, off + 1
  local function line()
    if pos > #s then return nil end
    local e = s:find('\n', pos, true) or (#s + 1)
    local l = s:sub(pos, e - 1)
    pos = e + 1
    return l
  end
  local first = line()
  if not first then return out end
  out[1] = first
  for _i = 1, (more and more(first) or 0) do
    local l = line()
    if l == nil then break end
    out[#out + 1] = l
  end
  return out
end
-- the file holding item k: the last f with firsts[f] <= k
local function file_of(firsts, k)
  local f = nil
  for i, x in ipairs(firsts) do
    if x <= k then f = i else break end
  end
  return f
end

-- books.txt: a B line per book, with what the library shows; the rest is in the book's head file
local function load_books()
  D.books = {}
  package_lines('books.txt', function(l)
    local f = split(l, '\t')
    if f[1] == 'B' and f[2] and f[2]:match('^%w+$') then
      local bk = { id = f[2], title = f[3] or '', deva = f[4] or '', short = f[5] or '', tag = f[6] or '',
                   chapter = f[7] or 'Chapter', verse = f[8] or 'verse', verses = f[9] or 'verses', sub = f[10] or '',
                   notes = f[11] or 'notes', nchap = tonumber(f[12]) or 0, total = tonumber(f[13]) or 0,
                   single = f[14] == '-', label = {}, parts = split(f[15] or '', ','), stamp = f[16] or '',
                   bytes = tonumber(f[17]) or 0, chapters = {}, start = {}, vfirst = {}, xfirst = {},
                   about = {}, ready = false }
      if f[14] and f[14] ~= '' and f[14] ~= '-' then bk.label = split(f[14], ',') end
      D.books[#D.books + 1] = bk
    end
  end)
  return #D.books > 0
end

-- about.txt, when About opens
local function load_about()
  if D.about then return end
  D.about = {}
  local byid = {}
  for _i, bk in ipairs(D.books) do byid[bk.id] = bk; bk.about = {} end
  package_lines('about.txt', function(l)
    local f = split(l, '\t')
    if f[1] == 'A' then
      local list = byid[f[2]] and byid[f[2]].about or D.about
      list[#list + 1] = f[3] or ''
    end
  end)
end

-- how a verse is cited: 2.47, or 1.2.3 for a book whose chapters have labels, or 7 for a book
-- of one chapter
local function chapter_label(bk, c) return bk.label[c] or tostring(c) end
local function cite(bk, c, v)
  if bk.single then return tostring(v) end
  return chapter_label(bk, c) .. '.' .. v
end
local function cite_ref(bk, ref)
  local c, v = (ref or ''):match('^(%d+)%.(%d+)$')
  if not c then return ref end
  return cite(bk, tonumber(c), tonumber(v))
end

-- the book's head file, from storage: its chapters and where its verses and entries are
local function load_head(bk)
  local s = sread(bk.id .. '-head.txt')
  if not s then return false end
  local chapters, vfirst, xfirst = {}, {}, {}
  for l in s:gmatch('[^\n]+') do
    local f = split(l, '\t')
    if f[1] == 'C' and tonumber(f[2]) then
      local n = tonumber(f[2])
      chapters[n] = { n = n, count = tonumber(f[3]) or 0, title = f[4] or '', name = f[5] or '' }
    elseif f[1] == 'F' then
      for x in (f[2] or ''):gmatch('%d+') do vfirst[#vfirst + 1] = tonumber(x) end
    elseif f[1] == 'X' then
      for x in (f[2] or ''):gmatch('%d+') do xfirst[#xfirst + 1] = tonumber(x) end
    end
  end
  local start, first = {}, 0
  for c = 1, #chapters do start[c] = first; first = first + chapters[c].count end
  if #chapters == 0 or #vfirst == 0 or first ~= bk.total then return false end
  bk.chapters, bk.start, bk.vfirst, bk.xfirst = chapters, start, vfirst, xfirst
  return true
end

-- a book is ready when its files in storage are those of this version of the app (its stamp)
local function book_ready(bk)
  if bk.ready then return true end
  local st = sread(bk.id .. '-ok.txt')
  if st and st:match('^%s*(.-)%s*$') == bk.stamp and load_head(bk) then bk.ready = true end
  return bk.ready
end

local function book() return D.books[S.b] end
local function book_index(id)
  for i, bk in ipairs(D.books) do if bk.id == id then return i end end
end

-- the verse c.v of book b (ready) with its printed words, or nil and a reason
function D.load_verse(b, c, v)
  local bk = D.books[b]
  local ch = bk and bk.chapters[c]
  if not ch or v < 1 or v > ch.count then return nil, 'no such verse' end
  local ref = c .. '.' .. v
  local k = bk.start[c] + v - 1
  local fi = file_of(bk.vfirst, k)
  local name = string.format('%s-v%02d.txt', bk.id, (fi or 1) - 1)
  local s = fi and sfile(name, 'v')
  if not s then return nil, 'missing ' .. name end
  local off = offsets(name, 'v')[k - bk.vfirst[fi] + 1]
  local head = 'V\t' .. bk.id .. '\t' .. ref .. '\t'
  local lines = off and lines_at(s, off, function(first) return tonumber(first:match('\t(%d+)$')) or 0 end)
  if not lines or not lines[1] or lines[1]:sub(1, #head) ~= head then return nil, 'verse ' .. cite(bk, c, v) .. ' not found' end
  local f = split(lines[1], '\t')
  local vs = { b = b, c = c, v = v, ref = ref, speaker = f[4] or '', en = f[5] or '', notes = split(f[6] or '', '\x1f'),
               lines = {}, toks = {}, ntok = tonumber(f[8]) or 0 }
  for i = 2, #lines do
    local t = split(lines[i], '\t')
    if t[1] == 'T' then
      local tok = { printed = t[2] or '', padas = {}, words = {} }
      for _j, p in ipairs(split(t[3] or '', '\x1e')) do
        local q = split(p, '\x1f')
        tok.padas[#tok.padas + 1] = { d = q[1] or '', g = q[2] or '' }
      end
      for _j, w in ipairs(split(t[4] or '', '\x1e')) do
        local q = split(w, '\x1f')
        tok.words[#tok.words + 1] = { d = q[1] or '', gram_k = tonumber(q[2]), sense = q[3] or '',
                                      lex_k = tonumber(q[4]) }
      end
      vs.toks[#vs.toks + 1] = tok
    end
  end
  local k = 0
  for _i, line in ipairs(split(f[7] or '', '\x1e')) do
    local items = {}
    for _j, it in ipairs(split(line, '\x1f')) do
      if it:sub(1, 1) == '~' then items[#items + 1] = { s = it:sub(2) }
      else k = k + 1; items[#items + 1] = { s = it, k = k } end
    end
    vs.lines[#vs.lines + 1] = items
  end
  vs.ntok = math.min(vs.ntok, #vs.toks)
  return vs
end

------------------------------------------------------------------ verse layout

-- items of width w cut into rows no wider than CW; a line that must wrap is cut into rows of
-- about equal width, so no word is left alone on the last row
local function rows_of(units, gap)
  local total = 0
  for i, u in ipairs(units) do total = total + u.w + (i > 1 and gap or 0) end
  local n = math.max(1, -((-total) // CW))
  local target = n > 1 and math.min(CW, total / n * 1.1 + gap) or CW
  local rows, row, x = {}, {}, 0
  for _i, u in ipairs(units) do
    if #row > 0 and (x + u.w > CW or x + u.w > target) then rows[#rows + 1] = row; row, x = {}, 0 end
    row[#row + 1] = u
    x = x + u.w + gap
  end
  if #row > 0 then rows[#rows + 1] = row end
  -- never a row of punctuation alone: the word before it goes down with it
  local last = rows[#rows]
  if #rows > 1 and not last[1].k and #rows[#rows - 1] > 1 then
    local only_punct = true
    for _i, u in ipairs(last) do if u.k then only_punct = false end end
    if only_punct then table.insert(last, 1, table.remove(rows[#rows - 1])) end
  end
  return rows
end

-- x of each unit, the row centred
local function place(row, gap)
  local w = 0
  for i, u in ipairs(row) do w = w + u.w + (i > 1 and gap or 0) end
  local x = M + (CW - w) // 2
  for _i, u in ipairs(row) do u.x = math.floor(x); x = x + u.w + gap end
end

-- the verse as pages of items: shloka rows, padachheda rows, speaker, translation, notes
local function layout_verse()
  more_time()
  local vs = D.verse
  local items = {}
  local spx, ppx = px(1), px(2)
  local sp = width(spx, ' ')
  if sp < 4 then sp = spx // 3 end
  for _i, line in ipairs(vs.lines) do
    local units = {}
    for _j, it in ipairs(line) do units[#units + 1] = { s = it.s, k = it.k, w = width(spx, it.s) } end
    for _j, row in ipairs(rows_of(units, sp)) do
      place(row, sp)
      items[#items + 1] = { kind = 'deva', units = row, px = spx, h = dlh(spx) }
    end
  end
  items[#items + 1] = { kind = 'gap', h = 6 }
  if cfg.pada then
    items[#items + 1] = { kind = 'rule', h = 20 }
    local glh = lh('small')
    for _i, line in ipairs(vs.lines) do
      local units = {}
      for _j, it in ipairs(line) do
        local tok = it.k and vs.toks[it.k]
        for _p, pd in ipairs(tok and tok.padas or {}) do
          local dw = width(ppx, pd.d)
          local gl = pd.g ~= '' and kit.wrap(pd.g, 'small', math.min(CW, math.max(dw, 150))) or {}
          while #gl > 3 do table.remove(gl) end
          local w = dw
          for _q, l in ipairs(gl) do w = math.max(w, width('small', l)) end
          units[#units + 1] = { s = pd.d, dw = dw, gl = gl, k = it.k, w = math.min(CW, w) }
        end
      end
      for _j, row in ipairs(rows_of(units, UNIT_GAP)) do
        place(row, UNIT_GAP)
        local n = 0
        for _q, u in ipairs(row) do n = math.max(n, #u.gl) end
        -- the meaning right under its word, and more room before the next row, so it reads as one
        local goff = ppx * 5 // 4 + 2
        items[#items + 1] = { kind = 'pada', units = row, px = ppx, glh = glh, goff = goff, h = goff + n * glh + 14 }
      end
    end
  end
  local function text(s, fname, block)
    for _i, l in ipairs(kit.wrap(s, fname, CW)) do
      items[#items + 1] = { kind = 'text', s = l, font = fname, h = lh(fname) + 2, x = M, block = block }
    end
  end
  if cfg.en and vs.en ~= '' then
    items[#items + 1] = { kind = 'rule', h = 14, block = 'en' }
    if vs.speaker ~= '' then text(vs.speaker, 'small', 'en') end
    text(vs.en, cfg.size, 'en')
  end
  if cfg.notes and #vs.notes > 0 and D.books[vs.b].notes == 'commentary' then
    -- a commentary is read like the translation, a paragraph at a time; its footnotes are small
    items[#items + 1] = { kind = 'rule', h = 20 }
    for _i, n in ipairs(vs.notes) do
      more_time()
      text(n, n:sub(1, 6) == 'Note: ' and 'small' or cfg.size)
      items[#items + 1] = { kind = 'gap', h = 8 }
    end
  elseif cfg.notes and #vs.notes > 0 then
    items[#items + 1] = { kind = 'gap', h = 10 }
    for i, n in ipairs(vs.notes) do text((#vs.notes > 1 and (i .. '. ') or 'Note: ') .. n, 'small') end
  end
  -- the translation stays in one piece: when it does not fit under the padachheda but fits on a
  -- page of its own, it starts the next page
  local block_h, started = {}, {}
  for _i, it in ipairs(items) do
    if it.block then block_h[it.block] = (block_h[it.block] or 0) + it.h end
  end
  local pages, cur, y = {}, {}, TOP + 6
  for _i, it in ipairs(items) do
    local spacer = it.kind == 'rule' or it.kind == 'gap'
    local need = it.h
    if it.block and not started[it.block] then
      started[it.block] = true
      if block_h[it.block] <= BAR_Y - 4 - (TOP + 6) then need = block_h[it.block] end
    end
    if y + need > BAR_Y - 4 and #cur > 0 then
      pages[#pages + 1] = cur; cur, y = {}, TOP + 6
    end
    if not (spacer and #cur == 0) then       -- a page never starts with a rule or a gap
      it.y = y
      cur[#cur + 1] = it
      y = y + it.h
    end
  end
  if #cur > 0 then pages[#pages + 1] = cur end
  V.pages = pages
  if S.page > #pages then S.page = #pages end
end

local function verse_pages()
  if not V.pages then layout_verse() end
  return V.pages
end

-- the printed word under (x, y) on the verse screen: the row under y, then the nearest word in it
local function word_at(x, y)
  for _i, it in ipairs(verse_pages()[S.page] or {}) do
    if (it.kind == 'deva' or it.kind == 'pada') and y >= it.y and y < it.y + it.h then
      local best, bd = nil, nil
      for _j, u in ipairs(it.units) do
        if u.k then
          local d = x < u.x and u.x - x or (x > u.x + u.w and x - u.x - u.w or 0)
          if not bd or d < bd then best, bd = u.k, d end
        end
      end
      return best
    end
  end
end

------------------------------------------------------------------ a book into storage

-- the first time a book is opened (or when the app brings a new version of it), its bundle is
-- unpacked into storage: a slice at each tick (INST_BYTES or INST_MS, whichever comes first), so no
-- callback runs long, with a progress screen; any tap moves it on too, should ticks not come. A
-- bundle in parts is read part after part (a file of the book never spans two parts).
local INST = nil
local INST_BYTES, INST_MS = 48000, 450

local function install_fail(why)
  local I = INST
  if not I then return end
  close(I.r)
  I.r, I.err = nil, why
end

local function install_finish()
  local I = INST
  local bk = D.books[I.b]
  close(I.r)
  I.r = nil
  if I.left > 0 or I.nfiles == 0 then return install_fail('the bundle ends early') end
  local ok, names = pcall(function() return ctx.storage:list() end)
  if ok and type(names) == 'table' then         -- files of an earlier version that this one has not
    local pre = bk.id .. '-'
    for _i, n in ipairs(names) do
      if type(n) == 'string' and n:sub(1, #pre) == pre and not I.names[n] and n ~= bk.id .. '-ok.txt' then
        pcall(function() ctx.storage:remove(n) end)
      end
    end
  end
  cache_clear()
  D.grams[bk.id] = nil
  if not load_head(bk) then return install_fail('the book does not read back from storage') end
  local wrote, why = swrite(bk.id .. '-ok.txt', bk.stamp)
  if not wrote then return install_fail(why) end
  bk.ready = true
  cfg.prep[bk.id] = I.pos .. ' ' .. math.max(0, (kit.now_ms() or I.t0) - I.t0)
  INST = nil
  pcall(function() ctx:set_tick(60000) end)   -- nothing more to do: ticks seldom
  I.after()
end

local function install_step()
  local I = INST
  if not I or not I.r then return end
  more_time()
  local t0, got = kit.now_ms(), 0
  local ok, e = pcall(function()
    while got < INST_BYTES do
      if t0 and (kit.now_ms() or t0) - t0 > INST_MS then break end
      local l = I.r:read_line()
      if l == nil then
        close(I.r)
        I.r, I.part = nil, I.part + 1
        local name = D.books[I.b].parts[I.part]
        if not name then I.eof = true; break end
        I.r = open_text(name)
        if not I.r then error('the reader could not open ' .. name) end
        l = I.r:read_line()
        if l == nil then error(name .. ' is empty') end
      end
      got = got + #l + 1
      if I.left == 0 then
        local name, n = l:match('^\1([%w%-%.]+)\t(%d+)$')
        if not name then error('the bundle is damaged') end
        I.name, I.left, I.buf = name, tonumber(n), {}
      else
        I.buf[#I.buf + 1] = l
        I.left = I.left - 1
      end
      if I.left == 0 and I.name then
        local wrote, why = swrite(I.name, table.concat(I.buf, '\n') .. '\n')
        if not wrote then error('could not save ' .. I.name .. ': ' .. why) end
        I.names[I.name], I.nfiles = true, I.nfiles + 1
        I.name, I.buf = nil, nil
      end
    end
  end)
  I.pos = I.pos + got
  if not ok then return install_fail(tostring(e)) end
  if I.eof then install_finish() end
end

local function start_install(b, after)
  local bk = D.books[b]
  local first = bk.parts[1] or ''
  local r = open_text(first)
  if not r then S.err = 'the reader could not open ' .. (first ~= '' and first or 'the book'); return end
  INST = { b = b, after = after, r = r, part = 1, pos = 0, left = 0, nfiles = 0, names = {}, t0 = kit.now_ms() or 0,
           back = S.screen }
  S.screen = 'install'
  pcall(function() ctx:set_tick(40) end)
  install_step()
end

local function install_cancel()
  local I = INST
  if not I then return end
  close(I.r)
  INST = nil
  pcall(function() ctx:set_tick(60000) end)
  S.screen = (I.back == 'install' or not I.back) and 'library' or I.back
end

-- after(): once book b is in storage (at once when it is)
local function with_book(b, after)
  local bk = D.books[b]
  if not bk or INST then return end
  more_time()
  if book_ready(bk) then after() else start_install(b, after) end
end

------------------------------------------------------------------ navigation

local function chapter_of(c) return book().chapters[c] end

local function open_verse(b, c, v, page)
  more_time()
  if not book_ready(D.books[b]) then S.err = 'the book is not in storage'; return false end
  local vs, err = D.load_verse(b, c, v)
  if not vs then S.err = err; return false end
  D.verse = vs
  S.b, S.c, S.v, S.page, S.screen = b, c, v, page or 1, 'verse'
  V.pages = nil
  verse_pages()                       -- laid out now, so drawing has nothing slow to do
  cfg.book, cfg.last[book().id] = book().id, vs.ref
  save_cfg()
  return true
end

local function step_verse(d)
  local c, v = S.c, S.v + d
  if v < 1 then
    if c == 1 then return end
    c = c - 1; v = chapter_of(c).count
  elseif v > chapter_of(c).count then
    if c == #book().chapters then return end
    c = c + 1; v = 1
  end
  open_verse(S.b, c, v, 1)
end

local function page_verse(d)
  local n = #verse_pages()
  if d > 0 and S.page < n then S.page = S.page + 1
  elseif d < 0 and S.page > 1 then S.page = S.page - 1
  else step_verse(d) end
end

-- the book's grammar labels, read when a word page first needs them
local function grams(bk)
  local g = D.grams[bk.id]
  if g then return g end
  g = {}
  local s = sread(bk.id .. '-g.txt') or ''
  for l in s:gmatch('([^\n]*)\n') do g[#g + 1] = l end
  D.grams[bk.id] = g
  return g
end

-- the book's lexicon entries keys (numbers from 0) -> { base, mean }
local function lexicon(bk, keys)
  local out = {}
  for _i, k in ipairs(keys) do
    local fi = file_of(bk.xfirst, k)
    local name = string.format('%s-x%02d.txt', bk.id, (fi or 1) - 1)
    local s = fi and sfile(name, 'x')
    local off = s and offsets(name, 'x')[k - bk.xfirst[fi] + 1]
    local l = off and lines_at(s, off)[1]
    local pre = k .. '\t'
    if l and l:sub(1, #pre) == pre then
      local q = split(l:sub(#pre + 1), '\x1f')
      out[k] = { base = q[1] or '', mean = q[2] or '' }
    end
  end
  return out
end

-- a printed word's words get their grammar and meaning (once)
local function resolve_words(tok)
  if tok.resolved then return end
  local bk = D.books[D.verse.b]
  local g = grams(bk)
  local keys = {}
  for _i, wd in ipairs(tok.words) do if wd.lex_k then keys[#keys + 1] = wd.lex_k end end
  local lx = lexicon(bk, keys)
  for _i, wd in ipairs(tok.words) do
    local e = (wd.lex_k and lx[wd.lex_k]) or { base = '', mean = '' }
    wd.label = e.base ~= '' and (wd.d .. '  (' .. e.base .. ')') or wd.d
    wd.gram = (wd.gram_k and g[wd.gram_k + 1]) or ''
    wd.mean = e.mean
  end
  tok.resolved = true
end

-- the word page: the printed word, then a row per word it is made of: the word (with its base
-- form), its grammar and meaning
local function layout_word()
  local tok = D.verse.toks[S.tok]
  more_time()
  resolve_words(tok)
  local rows = {}
  local wlh = dlh(px(3))
  for i, wd in ipairs(tok.words) do
    local lines = { wd.gram }
    local m = wd.sense ~= '' and wd.sense or ''
    if wd.mean ~= '' and wd.mean ~= wd.sense then m = (m ~= '' and (m .. ' - ') or '') .. wd.mean end
    for _j, l in ipairs(kit.wrap(m, 'small', CW - 16)) do
      if #lines >= 4 then break end
      lines[#lines + 1] = l
    end
    rows[#rows + 1] = { idx = i, label = wd.label, lines = lines, h = wlh + #lines * (lh('small') + 1) + 10 }
  end
  local y0 = TOP + dlh(px(4)) + 14
  local pages, cur, y = {}, {}, y0
  for _i, r in ipairs(rows) do
    if (#cur >= 6 or y + r.h > BAR_Y - 4) and #cur > 0 then pages[#pages + 1] = cur; cur, y = {}, y0 end
    r.y = y; cur[#cur + 1] = r; y = y + r.h
  end
  if #cur > 0 then pages[#pages + 1] = cur end
  V.wpages = pages
end

local function open_word(k)
  local vs = D.verse
  if not vs or k < 1 or k > vs.ntok then return end
  more_time()
  S.tok, S.wpage, S.screen = k, 1, 'word'
  layout_word()
end

local function page_word(d)
  local n = #V.wpages
  if d > 0 and S.wpage < n then S.wpage = S.wpage + 1
  elseif d < 0 and S.wpage > 1 then S.wpage = S.wpage - 1
  else
    local k = S.tok + d
    if k >= 1 and k <= D.verse.ntok then open_word(k) end
  end
end

local function back_to_verse() S.screen = 'verse' end

------------------------------------------------------------------ drawing

-- the button bar; a label may be a list, longest first: the first that fits its button is drawn
local function bar(gg, labels)
  local n = #labels
  local bw = math.floor((CW - (n - 1) * 8) / n)
  for i, l in ipairs(labels) do
    local label = l
    if type(l) == 'table' then
      label = l[#l]
      for _j, s in ipairs(l) do
        if width('medium', s) <= bw - 10 then label = s; break end
      end
    end
    kit.button(gg, M + (i - 1) * (bw + 8), BAR_Y + 4, bw, 48, label, { font = 'medium' })
  end
end
local function bar_hit(x, y, n)
  if y < BAR_Y then return nil end
  local bw = math.floor((CW - (n - 1) * 8) / n)
  local i = math.floor((x - M) / (bw + 8)) + 1
  if i >= 1 and i <= n then return i end
end
local function title_bar(gg, left, right)
  gg:text(M, 14, left, { font = font('medium') })
  if right then gg:text(W - M - width('small', right), 18, right, { font = font('small') }) end
  gg:line(M, TOP - 6, W - M, TOP - 6)
end
local function centred(gg, s, fname, y)
  gg:text(M + math.floor(math.max(0, (CW - width(fname, s)) / 2)), y, s, { font = font(fname) })
end
local function fit(s, fname, maxw)
  if width(fname, s) <= maxw then return s end
  while #s > 1 and width(fname, s .. '~') > maxw do s = kit.drop_last(s) end
  return s .. '~'
end

-- the library: a row per book, its Devanagari title in a size the verses use (each new .ttf size
-- is slow to open), with how far it was read
local LIB_Y, LIB_H = TOP + 8, 150
local function lib_per_page() return (BAR_Y - 4 - LIB_Y) // LIB_H end
local function lib_pages() return math.max(1, -((-#D.books) // lib_per_page())) end
local function continue_label()
  local b = book_index(cfg.book)
  local bk = D.books[b or 1]
  local ref = b and cfg.last[bk.id] and cite_ref(bk, cfg.last[bk.id])
  if ref then return { 'Continue ' .. bk.tag .. ' ' .. ref, bk.tag .. ' ' .. ref, 'Read ' .. ref } end
  local one = cite(bk, 1, 1)
  return { 'Start ' .. bk.tag .. ' ' .. one, bk.tag .. ' ' .. one, 'Start ' .. one }
end
local function draw_library(gg)
  local np = lib_pages()
  if S.lpage > np then S.lpage = np end
  title_bar(gg, 'Sanskrit Library', np > 1 and (S.lpage .. '/' .. np) or (#D.books .. ' books'))
  local per = lib_per_page()
  for k = 1, per do
    local bk = D.books[(S.lpage - 1) * per + k]
    if not bk then break end
    local y = LIB_Y + (k - 1) * LIB_H
    gg:text(M, y, bk.deva, { font = font(px(4)) })
    y = y + dlh(px(4))
    gg:text(M, y, fit(bk.title, 'medium', CW), { font = font('medium') })
    y = y + lh('medium') + 4
    gg:text(M, y, fit(bk.sub, 'small', CW), { font = font('small') })
    y = y + lh('small') + 2
    local info = (bk.single and '' or (bk.nchap .. ' ' .. bk.chapter:lower() .. (bk.nchap > 1 and 's' or '') .. ', '))
      .. bk.total .. ' ' .. bk.verses .. (cfg.last[bk.id] and ('; read up to ' .. cite_ref(bk, cfg.last[bk.id])) or '')
    gg:text(M, y, fit(info, 'small', CW), { font = font('small') })
    local ly = LIB_Y + k * LIB_H - 10
    gg:line(M, ly, W - M, ly)
  end
  bar(gg, { continue_label(), 'Settings' })
end

-- a book's home: its chapters; a short book has room for each chapter's Devanagari name, a long
-- one gets rows that fit the screen
local function home_rows(bk)
  local n = #bk.chapters
  if n > 8 then return 112, math.min(34, (BAR_Y - 4 - 112) // n), false end
  return 112, 84, true
end
local function read_label(bk)
  local ref = cfg.last[bk.id] and cite_ref(bk, cfg.last[bk.id])
  if ref then return { 'Continue ' .. ref, 'Read ' .. ref, ref } end
  local one = cite(bk, 1, 1)
  return { 'Start at ' .. one, 'Start ' .. one }
end
local function draw_home(gg)
  local bk = book()
  centred(gg, bk.deva, px(4), 6)
  centred(gg, bk.short .. ' - ' .. bk.sub, 'small', 66)
  gg:line(M, 96, W - M, 96)
  local y0, rh, roomy = home_rows(bk)
  local nw = 34                       -- the chapter numbers' column: wider for labels like 2.1
  for c = 1, #bk.chapters do nw = math.max(nw, width('medium', chapter_label(bk, c)) + 12) end
  for c = 1, #bk.chapters do
    local ch = bk.chapters[c]
    local y = y0 + (c - 1) * rh
    gg:text(M, y + 6, chapter_label(bk, c), { font = font('medium') })
    local cnt = tostring(ch.count)
    gg:text(W - M - width('small', cnt), y + 9, cnt, { font = font('small') })
    gg:text(M + nw, y + 6, fit(ch.title, 'medium', CW - nw - 40), { font = font('medium') })
    if roomy and ch.name ~= '' then gg:text(M + nw, y + 6 + lh('medium') + 4, ch.name, { font = font(px(2)) }) end
  end
  bar(gg, { 'Books', read_label(bk), 'Settings' })
end

-- the chapter's verse buttons: columns and height so that the longest chapter (100) fits
local function grid_geom(ch)
  local cols = ch.count > 84 and 8 or ch.count > 60 and 7 or 6
  local gap, y0 = 6, 150
  local cw = math.floor((CW - (cols - 1) * gap) / cols)
  local rows = math.max(1, -((-ch.count) // cols))
  local chh = math.min(42, (BAR_Y - 4 - y0) // rows - gap)
  return cols, cw, chh, gap, y0
end
local function draw_chapter(gg)
  local ch = chapter_of(S.c)
  local bk = book()
  title_bar(gg, bk.single and bk.short or (bk.chapter .. ' ' .. chapter_label(bk, S.c)), ch.count .. ' ' .. bk.verses)
  for i, l in ipairs(kit.wrap(ch.title, 'small', CW)) do
    if i > 2 then break end
    gg:text(M, TOP + (i - 1) * (lh('small') + 2), l, { font = font('small') })
  end
  if ch.name ~= '' then centred(gg, ch.name, px(1), TOP + 46) end
  local cols, cw, chh, gap, y0 = grid_geom(ch)
  local last_c, last_v = (cfg.last[bk.id] or ''):match('^(%d+)%.(%d+)$')
  for v = 1, ch.count do
    local r, col = (v - 1) // cols, (v - 1) % cols
    local x, y = M + col * (cw + gap), y0 + r * (chh + gap)
    local here = tonumber(last_c) == S.c and tonumber(last_v) == v
    kit.button(gg, x, y, cw, chh, tostring(v), { font = 'medium', line_width = here and 4 or 1 })
  end
  bar(gg, { 'Back', 'From 1' })
end

local function draw_verse(gg)
  local vs = D.verse
  local pages = verse_pages()
  local ch = chapter_of(vs.c)
  title_bar(gg, D.books[vs.b].short .. ' ' .. cite(D.books[vs.b], vs.c, vs.v), (#pages > 1 and (S.page .. '/' .. #pages .. '   ') or '') .. vs.v .. ' of ' .. ch.count)
  for _i, it in ipairs(pages[S.page] or {}) do
    if it.kind == 'deva' then
      local f = font(it.px)
      for _j, u in ipairs(it.units) do gg:text(u.x, it.y, u.s, { font = f }) end
    elseif it.kind == 'pada' then
      local f, g = font(it.px), font('small')
      local gy = it.y + it.goff
      for _j, u in ipairs(it.units) do
        gg:text(math.floor(u.x + (u.w - u.dw) / 2), it.y, u.s, { font = f })
        for q, l in ipairs(u.gl) do
          gg:text(math.floor(u.x + (u.w - width('small', l)) / 2), gy + (q - 1) * it.glh, l, { font = g })
        end
      end
    elseif it.kind == 'rule' then
      gg:line(M + 140, it.y + it.h // 2, W - M - 140, it.y + it.h // 2)
    elseif it.kind == 'text' then
      gg:text(it.x, it.y, it.s, { font = font(it.font) })
    end
  end
  bar(gg, { '< Prev', cfg.pada and 'Pada: on' or 'Pada: off', 'Next >' })
end

local function draw_word(gg)
  local vs = D.verse
  local tok = vs.toks[S.tok]
  local pages = V.wpages or {}
  if S.wpage > #pages then S.wpage = math.max(1, #pages) end
  title_bar(gg, cite(D.books[vs.b], vs.c, vs.v) .. '  word ' .. S.tok .. ' of ' .. vs.ntok, #pages > 1 and (S.wpage .. '/' .. #pages) or nil)
  centred(gg, tok.printed, px(4), TOP + 4)
  gg:line(M, TOP + dlh(px(4)) + 8, W - M, TOP + dlh(px(4)) + 8)
  local wf, sf, wlh = font(px(3)), font('small'), dlh(px(3))
  for _i, r in ipairs(pages[S.wpage] or {}) do
    gg:text(M, r.y, r.label, { font = wf })
    local y = r.y + wlh
    for _j, l in ipairs(r.lines) do
      gg:text(M + 16, y, l, { font = sf })
      y = y + lh('small') + 1
    end
  end
  if #tok.words == 0 then gg:text(M, TOP + 80, 'No word analysis for this word.', { font = font('medium') }) end
  bar(gg, { '< Word', 'Back', 'Word >' })
end

local SETTINGS = {
  { 'pada', function() return 'Padachheda and meanings: ' .. (cfg.pada and 'on' or 'off') end },
  { 'en', function() return 'Translation: ' .. (cfg.en and 'on' or 'off') end },
  { 'notes', function() return 'Notes and commentary: ' .. (cfg.notes and 'on' or 'off') end },
  { 'size', function() return 'English text size: ' .. cfg.size end },
  { 'dsize', function() return 'Devanagari size: ' .. cfg.dsize end },
  { 'about', function() return 'About and sources' end },
}
local function settings_rect(i) return M, TOP + 16 + (i - 1) * 70, CW, 58 end
local function draw_settings(gg)
  title_bar(gg, 'Settings')
  for i, s in ipairs(SETTINGS) do
    local x, y, w, h = settings_rect(i)
    kit.button(gg, x, y, w, h, s[2](), { font = 'medium' })
  end
  local y = TOP + 16 + #SETTINGS * 70 + 6
  for _i, l in ipairs(kit.wrap('Long press a word of a verse to open its page. The Devanagari is drawn with the .ttf font '
      .. 'picked in Ink App settings: Tiro Devanagari Hindi.', 'small', CW)) do
    gg:text(M, y, l, { font = font('small') }); y = y + lh('small') + 2
  end
  bar(gg, { 'Back' })
end

-- About: what holds for every book (books.txt's A lines for *), then each book's sources, in pages
local function layout_about()
  more_time()
  local items = {}
  local function para(s, fname, head)
    for i, l in ipairs(kit.wrap(s, fname, CW)) do
      items[#items + 1] = { s = l, font = fname, h = lh(fname) + 2, head = head and i == 1 }
    end
    items[#items + 1] = { h = head and 4 or 10 }
  end
  for _i, p in ipairs(D.about) do para(p, 'small') end
  for _i, bk in ipairs(D.books) do
    items[#items + 1] = { h = 8 }
    para(bk.title, 'medium', true)
    for _j, p in ipairs(bk.about) do para(p, 'small') end
  end
  local done = {}
  for _i, bk in ipairs(D.books) do
    local kb, ms = (cfg.prep[bk.id] or ''):match('^(%d+) (%d+)$')
    if kb then done[#done + 1] = string.format('%s %d KB in %.1f s', bk.short, tonumber(kb) // 1000, tonumber(ms) / 1000) end
  end
  if #done > 0 then
    items[#items + 1] = { h = 8 }
    para('Put into storage on this reader', 'medium', true)
    para(table.concat(done, '; ') .. '.', 'small')
  end
  local pages, cur, y = {}, {}, TOP + 6
  for _i, it in ipairs(items) do
    local need = it.head and it.h + 3 * (lh('small') + 2) or it.h   -- a heading keeps a few lines with it
    if y + need > BAR_Y - 4 and #cur > 0 then pages[#pages + 1] = cur; cur, y = {}, TOP + 6 end
    if it.s or #cur > 0 then it.y = y; cur[#cur + 1] = it; y = y + it.h end
  end
  if #cur > 0 then pages[#pages + 1] = cur end
  V.apages = pages
end
local function about_bar() return #(V.apages or {}) > 1 and { '< Prev', 'Back', 'Next >' } or { 'Back' } end
local function draw_about(gg)
  local pages = V.apages or {}
  title_bar(gg, 'About and sources', #pages > 1 and (S.apage .. '/' .. #pages) or nil)
  for _i, it in ipairs(pages[S.apage] or {}) do
    if it.s then gg:text(M, it.y, it.s, { font = font(it.font) }) end
  end
  bar(gg, about_bar())
end

-- a book going into storage: how far, and about how long it still takes
local function draw_install(gg)
  local I = INST
  local bk = I and D.books[I.b]
  title_bar(gg, 'Sanskrit Library')
  if not bk then return end
  local y = TOP + 70
  centred(gg, bk.deva, px(4), y)
  y = y + dlh(px(4)) + 6
  centred(gg, bk.title, 'medium', y)
  y = y + 90
  if I.err then
    for _i, l in ipairs(kit.wrap('The book could not be put into storage: ' .. I.err, 'medium', CW)) do
      gg:text(M, y, l, { font = font('medium') }); y = y + lh('medium') + 4
    end
    bar(gg, { 'Back' })
    return
  end
  local pct = bk.bytes > 0 and math.min(100, I.pos * 100 // bk.bytes) or 0
  centred(gg, 'Preparing the book: ' .. pct .. '%', 'medium', y)
  y = y + lh('medium') + 16
  gg:rect(M + 30, y, CW - 60, 26)
  local w = (CW - 64) * pct // 100
  if w > 0 then gg:rect(M + 32, y + 2, w, 22, { fill = true }) end
  y = y + 44
  local ms = (kit.now_ms() or I.t0) - I.t0
  if pct >= 5 and ms > 0 then
    local left = math.max(1, (ms * (bk.bytes - I.pos) // math.max(1, I.pos) + 999) // 1000)
    centred(gg, 'About ' .. left .. ' s more', 'small', y)
  end
  y = y + lh('small') + 30
  for _i, l in ipairs(kit.wrap('This happens once for each book (and again when an update brings a new version of it): '
      .. "the book is copied into the app's storage on the SD card, and from then on it opens from there, quickly.",
      'small', CW)) do
    gg:text(M, y, l, { font = font('small') }); y = y + lh('small') + 2
  end
  bar(gg, { 'Cancel' })
end

local DRAW = { library = draw_library, home = draw_home, chapter = draw_chapter, verse = draw_verse, word = draw_word,
               settings = draw_settings, about = draw_about, install = draw_install }

------------------------------------------------------------------ input

local function toggle(key)
  if key == 'size' or key == 'dsize' then
    local i = 1
    for k, s in ipairs(SIZES) do if s == cfg[key] then i = k end end
    cfg[key] = SIZES[i % #SIZES + 1]
  else
    cfg[key] = not cfg[key]
  end
  V.pages = nil
  save_cfg()
  if S.screen == 'verse' then verse_pages() end
end

local function open_settings(from) S.back_to, S.screen = from, 'settings' end
local function leave_settings()
  S.screen = S.back_to or 'library'
  if S.screen == 'verse' then V.pages = nil; verse_pages() end
end
local function open_about() more_time(); load_about(); S.apage, S.screen = 1, 'about'; layout_about() end
local function go_library() S.screen = 'library' end
local function go_book(b) with_book(b, function() S.b, S.screen = b, 'home' end) end
local function go_home() S.screen = 'home' end
local function go_chapter(c) more_time(); S.c = c; S.screen = 'chapter' end

local function continue_reading(b)
  local c, v = (cfg.last[D.books[b].id] or ''):match('^(%d+)%.(%d+)$')
  with_book(b, function()
    local bk = D.books[b]
    c, v = tonumber(c) or 1, tonumber(v) or 1
    if not bk.chapters[c] or v > bk.chapters[c].count then c, v = 1, 1 end
    open_verse(b, c, v, 1)
  end)
end
local function page_about(d)
  local n = #(V.apages or {})
  if d > 0 and S.apage < n then S.apage = S.apage + 1 elseif d < 0 and S.apage > 1 then S.apage = S.apage - 1 end
end

local function tap(x, y)
  local sc = S.screen
  if sc == 'install' then
    if bar_hit(x, y, 1) then install_cancel() else install_step() end
  elseif sc == 'library' then
    local b = bar_hit(x, y, 2)
    if b == 1 then continue_reading(book_index(cfg.book) or 1) elseif b == 2 then open_settings('library')
    elseif y >= LIB_Y then
      local k = math.floor((y - LIB_Y) / LIB_H) + 1
      local i = (S.lpage - 1) * lib_per_page() + k
      if k <= lib_per_page() and D.books[i] then go_book(i) end
    end
  elseif sc == 'home' then
    local b = bar_hit(x, y, 3)
    if b == 1 then go_library() elseif b == 2 then continue_reading(S.b) elseif b == 3 then open_settings('home')
    elseif y < 96 then go_library()
    else
      local y0, rh = home_rows(book())
      local c = math.floor((y - y0) / rh) + 1
      if y >= y0 and c >= 1 and c <= #book().chapters then go_chapter(c) end
    end
  elseif sc == 'chapter' then
    local b = bar_hit(x, y, 2)
    if b == 1 then go_home() elseif b == 2 then open_verse(S.b, S.c, 1, 1)
    else
      local ch = chapter_of(S.c)
      local cols, cw, chh, gap, y0 = grid_geom(ch)
      if y >= y0 and x >= M then
        local col = math.floor((x - M) / (cw + gap))
        local r = math.floor((y - y0) / (chh + gap))
        local v = r * cols + col + 1
        if col < cols and v >= 1 and v <= ch.count then open_verse(S.b, S.c, v, 1) end
      end
    end
  elseif sc == 'verse' then
    local b = bar_hit(x, y, 3)
    if b == 1 then page_verse(-1) elseif b == 3 then page_verse(1)
    elseif b == 2 then toggle('pada')
    elseif y < TOP then go_chapter(S.c) end
  elseif sc == 'word' then
    local b = bar_hit(x, y, 3)
    if b == 1 then page_word(-1) elseif b == 3 then page_word(1) elseif b == 2 then back_to_verse() end
  elseif sc == 'settings' then
    if bar_hit(x, y, 1) then leave_settings(); return end
    for i, s in ipairs(SETTINGS) do
      local rx, ry, rw, rh = settings_rect(i)
      if x >= rx and x < rx + rw and y >= ry and y < ry + rh then
        if s[1] == 'about' then open_about() else toggle(s[1]) end
      end
    end
  elseif sc == 'about' then
    local n = #about_bar()
    local b = bar_hit(x, y, n)
    if n == 1 and b then S.screen = 'settings'
    elseif b == 1 then page_about(-1) elseif b == 2 then S.screen = 'settings' elseif b == 3 then page_about(1) end
  end
end

local function long_press(x, y)
  if S.screen == 'verse' then
    local k = word_at(x, y)
    if k then open_word(k) end
  end
end

local function back()
  local sc = S.screen
  if sc == 'install' then install_cancel()
  elseif sc == 'word' then back_to_verse()
  elseif sc == 'verse' then go_chapter(S.c)
  elseif sc == 'chapter' then go_home()
  elseif sc == 'home' then go_library()
  elseif sc == 'settings' then leave_settings()
  elseif sc == 'about' then S.screen = 'settings'
  end
end

local function step(d)
  if S.screen == 'verse' then page_verse(d)
  elseif S.screen == 'word' then page_word(d)
  elseif S.screen == 'chapter' then
    local c = S.c + d
    if c >= 1 and c <= #book().chapters then go_chapter(c) end
  elseif S.screen == 'about' then page_about(d)
  elseif S.screen == 'library' then
    local p = S.lpage + d
    if p >= 1 and p <= lib_pages() then S.lpage = p end
  end
end

-- the release of a button, whatever the host calls the field
local function key_release(ev)
  local ph = ev.phase or ev.action or ev.state
  return ph == 'up' or ph == 'release' or ph == 'released' or ev.pressed == false or ev.down == false
end

function on_input(c, ev)
  if type(ev) == 'table' and ev.type == 'key' then
    -- Back on the library leaves the app. The reader leaves when the app passes on (returns false
    -- for) the RELEASE of the button, so a Back press made on the library is passed on with its
    -- repeats and its release. Only a press made there: the release of the Back press that
    -- brought you to the library must not leave (0.1.1 left from the chapter screen).
    if ev.key == 'back' and S.leaving and S.screen == 'library' then
      if key_release(ev) then S.leaving = false end
      return false
    end
    -- a button sends several events per press (down, up, repeats); only the first one counts
    if not kit.key_accepted(ev) then return true end
    if ev.key == 'back' and S.screen == 'library' then S.leaving = true; return false end
    S.leaving = false
  end
  local ok, e = pcall(function()
    if type(ev) ~= 'table' then return end
    if ev.type == 'pointer' then
      if ev.gesture == 'long' or ev.phase == 'hold' then
        if not S.held then long_press(ev.x or 0, ev.y or 0) end
        S.held = (ev.phase ~= 'up')
        return
      end
      if ev.phase ~= 'up' then return end
      if S.held then S.held = false; return end
      S.err = nil
      local g = ev.gesture
      if g == 'swipe_left' or g == 'swipe_up' then step(1)
      elseif g == 'swipe_right' or g == 'swipe_down' then step(-1)
      else tap(ev.x or 0, ev.y or 0) end
    elseif ev.type == 'key' then
      S.err = nil
      local k = ev.key
      if k == 'back' then back()
      elseif k == 'right' or k == 'down' then step(1)
      elseif k == 'left' or k == 'up' then step(-1) end
    end
  end)
  if not ok then S.err = tostring(e) end
  refresh()
  return true
end

function on_draw(c, gg)
  pcall(function() gg:clear(0) end)   -- the host keeps the last frame: without this, screens pile up
  local ok, e = pcall(function()
    if #D.books == 0 then
      gg:text(M, 100, 'The books are missing from this package.', { font = font('medium') })
      return
    end
    local f = DRAW[S.screen] or draw_library
    f(gg)
  end)
  if not ok then S.err = tostring(e) end
  if S.err then
    gg:text(M, BAR_Y - 26, kit.short('ERR ' .. S.err, 60), { font = font('small') })
  end
end

function on_load(c)
  more_time()                         -- the first .ttf sizes open here
  load_cfg()
  if not load_books() then S.err = 'no data' end
  S.b = book_index(cfg.book) or 1
end

-- ticks unpack a book into storage; the screen is drawn again every few percent (an e-ink
-- refresh takes time the unpacking can use), and when it is done or failed
function on_tick(c)
  local I = INST
  if not I or not I.r then return end
  local ok, e = pcall(install_step)
  if not ok then install_fail(tostring(e)) end
  local pct = I.pos * 100 // math.max(1, D.books[I.b].bytes)
  if INST ~= I or not I.r or pct >= (I.drawn or 0) + 4 then
    I.drawn = pct
    refresh()
  end
end

function on_leave()
  pcall(save_cfg)
end

__TEST = __TEST or {}
__TEST.api = { S = S, D = D, V = V, cfg = cfg, word_at = word_at, verse_pages = verse_pages, book_index = book_index,
               open_verse = open_verse, open_word = open_word, go_book = go_book, V_reset = function() V.pages = nil end,
               cite = cite, inst = function() return INST end, with_book = with_book, cache = CACHE }
