"""Download the books' sources into sources/cache/ (kept out of git).

    python -I tools/fetch_sources.py

- Annie Besant's translation, 4th edition (1922, public domain): the 18 chapters as Wikisource
  renders them (MediaWiki API, action=parse). One request every few seconds: the API answers
  "too many requests" to faster clients.
- Swami Vivekananda's Raja-Yoga (1896, public domain): Patanjali's Yoga Aphorisms, the four
  chapters of The Complete Works, volume 1, as Wikisource renders them.
- The Ashtavakra Gita: John Richards' translation (1994, released by him into the public domain)
  from English Wikisource, and the Sanskrit text from Sanskrit Wikisource.
- The Digital Corpus of Sanskrit (Oliver Hellwig, CC BY 4.0): the Gita's 18 chapters, the Yoga
  Sutras' four padas and the Ashtavakra Gita's 20 chapters in CoNLL-U, and the lookup tables dictionary.csv and word-senses.csv (about
  21 MB together).
- Tiro Devanagari Hindi and Sanskrit (SIL Open Font License) from google/fonts.

Files already present are kept. Nothing here comes from heritage.iitk.ac.in: its licence (HCAL)
forbids copying its modern translations by automated means.
"""
import json, os, sys, time, unicodedata, urllib.error, urllib.parse, urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
CACHE = os.path.join(os.path.dirname(HERE), 'sources', 'cache')
UA = {'User-Agent': 'personal-offline-reader/0.1'}
DCS = 'https://raw.githubusercontent.com/OliverHellwig/sanskrit/master/dcs/data/conllu/'
DCS_TREE = 'https://api.github.com/repos/OliverHellwig/sanskrit/git/trees/master?recursive=1'
FONTS = 'https://raw.githubusercontent.com/google/fonts/main/ofl/'


def get(url):
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=120) as r:
        return r.read()


def save(path, data):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    open(path, 'wb').write(data)
    print(f'  {os.path.relpath(path, CACHE)}  {len(data)} bytes')


VIVEKANANDA = ("The Complete Works of Swami Vivekananda/Volume 1/Raja-Yoga/Patanjali's Yoga Aphorisms - "
               + t for t in ('Concentration: Its Spiritual Uses', 'Concentration: Its Practice', 'Powers',
                             'Independence'))


def wikisource(path, page, site='en'):
    if os.path.exists(path) and os.path.getsize(path) > 5000:
        return
    q = urllib.parse.urlencode({'action': 'parse', 'page': page, 'prop': 'text', 'format': 'json'})
    for attempt in range(5):
        try:
            data = get(f'https://{site}.wikisource.org/w/api.php?' + q)
        except urllib.error.HTTPError as e:
            if e.code != 429:
                raise
            data = b''
        if b'"parse"' in data[:200]:
            save(path, data); break
        time.sleep(45)                        # rate limited: wait and ask again
    else:
        sys.exit(f'Wikisource kept refusing {page}')
    time.sleep(3)


def besant():
    for n in range(1, 19):
        wikisource(os.path.join(CACHE, 'besant', 'd%02dh.json' % n), f'Bhagavad-Gita (Besant 4th)/Discourse {n}')


def vivekananda():
    for n, page in enumerate(VIVEKANANDA, 1):
        wikisource(os.path.join(CACHE, 'vivekananda', 'ch%d.json' % n), page)


def ashtavakra():
    wikisource(os.path.join(CACHE, 'av', 'richards.json'), 'Ashtavakra Gita')
    wikisource(os.path.join(CACHE, 'av', 'sanskrit.json'), 'अष्टावक्रगीता', site='sa')


UP_SA = [('isha', 'ईशोपनिषत्'), ('mandukya', 'माण्डुक्योपनिषत्'), ('mundaka', 'मुण्डकोपनिषद्')]
UP_SA += [('katha%d' % (3 * a + v + 1), 'कठोपनिषत्/%s/%s' % (adh, val))
          for a, adh in enumerate(('प्रथमोध्यायः', 'द्वितीयोध्यायः'))
          for v, val in enumerate(('प्रथमवल्ली', 'द्वितीयवल्ली', 'तृतीयवल्ली'))]
UP_SA += [('shvet%d' % (n + 1), 'श्वेताश्वतरोपनिषत्/' + a) for n, a in enumerate((
    'प्रथमः अध्यायः', 'द्वितीयः अध्यायः', 'तृतीयः अध्यायः', 'चतुर्थः अध्यायः', 'पञ्चमः अध्यायः', 'षष्ठः अध्यायः'))]
# Hume's translation (1921), two scans on the Internet Archive: their OCR texts are compared
HUME = ['thirteenprincipa00hume', 'thirteenprincip00humegoog']


def upanishads():
    for key, page in UP_SA:
        wikisource(os.path.join(CACHE, 'up', 'sa_%s.json' % key), page, site='sa')
    for ident in HUME:
        path = os.path.join(CACHE, 'hume', ident + '.txt')
        if not os.path.exists(path):
            save(path, get(f'https://archive.org/download/{ident}/{ident}_djvu.txt'))


def dcs():
    tree = None
    nfc = lambda p: unicodedata.normalize('NFC', p)              # GitHub may give either form
    wanted = [(os.path.join(CACHE, 'dcs', 'bg%02d.conllu' % n), f'MBh, 6, BhaGī {n}-') for n in range(1, 19)]
    wanted += [(os.path.join(CACHE, 'ys', 'ys%d.conllu' % n), f'/Yogasūtra/Yogasūtra-000{n - 1}-YS, {n}-')
               for n in range(1, 5)]
    wanted += [(os.path.join(CACHE, 'av', 'av%02d.conllu' % n), '/Aṣṭāvakragīta/Aṣṭāvakragīta-%04d-Aṣṭāvakragīta, %d-'
                % (n - 1, n)) for n in range(1, 21)]
    wanted += [(os.path.join(CACHE, 'up', 'katha%d.conllu' % n), '/Kaṭhopaniṣad-%04d-KaṭhUp, %d-' % (n - 1, n))
               for n in range(1, 7)]
    wanted += [(os.path.join(CACHE, 'up', 'mundaka%d%d.conllu' % (m, k)), '/Muṇḍakopaniṣad-%04d-MuṇḍU, %d, %d-'
                % (2 * m + k - 3, m, k)) for m in range(1, 4) for k in (1, 2)]
    wanted += [(os.path.join(CACHE, 'up', 'shvet%d.conllu' % n), '/Śvetāśvataropaniṣad-%04d-ŚvetU, %d-' % (n - 1, n))
               for n in range(1, 7)]
    for path, key in wanted:
        if os.path.exists(path):
            continue
        if tree is None:
            tree = [t['path'] for t in json.loads(get(DCS_TREE))['tree']]
        name = next(p for p in tree if nfc(p).startswith('dcs/data/conllu/files/')
                    and key in nfc(p) and p.endswith('.conllu'))
        save(path, get('https://raw.githubusercontent.com/OliverHellwig/sanskrit/master/' + urllib.parse.quote(name)))
    for f in ('dictionary.csv', 'word-senses.csv'):
        path = os.path.join(CACHE, 'dcs', f)
        if not os.path.exists(path):
            save(path, get(DCS + 'lookup/' + f))


def fonts():
    for f in ('tirodevanagarihindi/TiroDevanagariHindi-Regular.ttf',
              'tirodevanagarisanskrit/TiroDevanagariSanskrit-Regular.ttf', 'tirodevanagarisanskrit/OFL.txt'):
        path = os.path.join(CACHE, 'fonts', os.path.basename(f))
        if not os.path.exists(path):
            save(path, get(FONTS + f))


if __name__ == '__main__':
    print('Besant (Wikisource)'); besant()
    print('Vivekananda (Wikisource)'); vivekananda()
    print('Ashtavakra Gita (Wikisource)'); ashtavakra()
    print('Upanishads (Sanskrit Wikisource, Hume on the Internet Archive)'); upanishads()
    print('Digital Corpus of Sanskrit'); dcs()
    print('Tiro Devanagari'); fonts()
    print('done:', CACHE)
