"""Is a translation fit to be shown? check(content, files) -> a list of what is wrong, empty when nothing is.

  python tools/validate.py 50498     the file content/50498.json against Nexon's post
"""
import json
import re
import subprocess
import sys
from pathlib import Path

HEB = re.compile(r'[֐-׿]')
FILE = re.compile(r"^[\w.+'()%-]+\.(png|gif|jpe?g|webp)$", re.I)
WHEN = re.compile(r'^20\d\d-\d\d-\d\dT\d\d:\d\dZ$')
KINDS = {'easy', 'hard', 'new', 'fix', 'change', 'do', 'gift'}
TOP = {'id', 'stamp', 'cat', 'date', 'version', 'title', 'line', 'short', 'fold', 'more', 'cover', 'banner', 'sections'}
SEC = {'id', 'title', 'sub', 'when', 'thumb', 'lead', 'group', 'now', 'chip', 'blocks'}


def check(c, files):
    bad = []
    say = lambda w, m: bad.append(f'{w}: {m}')

    def s(x, w, most=700, he=False, none=False):
        if x is None and none:
            return
        if not isinstance(x, str) or not x.strip():
            return say(w, 'a text is missing')
        if len(x) > most:
            say(w, f'{len(x)} letters, {most} at most')
        if re.search(r'<[a-z/!]|https?:|javascript:', x, re.I) and not re.search(r'<(Area|Tomb|Cliff)', x):
            say(w, 'a tag or a link inside a text')
        if x.count('{{') != x.count('}}') or x.count('`') % 2 or x.count('**') % 2:
            say(w, 'a mark that is not closed')
        if re.search(r'[​‎‏‪-‮⁦-⁩؜]', x):
            say(w, 'a hidden direction mark')
        if 'אירוע' in x:
            say(w, 'an in-game event is איוונט, not אירוע')
        if re.search(r'(?<![א-ת])[בהמולכש]?מזו(?![א-ת])', x):
            say(w, 'mesos are מסוס, not מזו')
        if he and not HEB.search(x):
            say(w, 'not in Hebrew')

    def pic(x, w):
        if not isinstance(x, str) or not (x in files or re.match(r'^@(map|mob|ui):.+', x)):
            say(w, f'no such picture in the post: {x}')

    def rows(x, w, n, most=80):
        if not isinstance(x, list) or not x or len(x) > most:
            return say(w, 'a list of 1 to %d is needed' % most) or []
        for r in x:
            if n and (not isinstance(r, list) or len(r) not in n):
                say(w, f'a row of {n} parts is needed: {str(r)[:60]}')
                return []
        return x

    if not isinstance(c, dict):
        return ['not an object']
    for k in set(c) - TOP:
        say('post', f'unknown field {k}')
    s(c.get('title'), 'title', 60, True)
    s(c.get('line'), 'line', 90, none=True)
    if not re.match(r'^20\d\d-\d\d-\d\d$', str(c.get('date'))):
        say('date', 'YYYY-MM-DD')
    for x in rows(c.get('short'), 'short', None, 4):
        s(x, 'short', 90, True)
    bn = c.get('banner')
    if bn is not None:
        if not isinstance(bn, dict) or set(bn) - {'pic', 'tag', 'dir'} or not isinstance(bn.get('pic'), str):
            say('banner', '{"pic": <a game name>, "tag": <2-3 Hebrew words>, "dir": up|down|new|null}')
        else:
            s(bn.get('tag'), 'banner tag', 26, True)
            if bn.get('dir') not in (None, 'up', 'down', 'new'):
                say('banner', 'dir is up, down, new or null')
    if c.get('cover') is not None:
        say('cover', 'no cover: the post opens with Nexon\'s picture or none')
    seen = set()
    for n, e in enumerate(rows(c.get('sections'), 'sections', None, 60)):
        w = f"section {n + 1} ({e.get('id') if isinstance(e, dict) else '?'})"
        if not isinstance(e, dict):
            say(w, 'not an object')
            continue
        for k in set(e) - SEC:
            say(w, f'unknown field {k}')
        if not re.match(r'^[a-z][a-z0-9-]{0,30}$', str(e.get('id'))) or e['id'] in seen:
            say(w, 'an id of small letters, once')
        seen.add(e.get('id'))
        s(e.get('title'), w + ' title', 40, True)
        if isinstance(e.get('title'), str) and re.match(r'\W*[A-Za-z]', e['title']):
            say(w + ' title', 'starts with a Hebrew word; the English name goes in sub')
        s(e.get('sub'), w + ' sub', 60, none=True)
        s(e.get('lead'), w + ' lead', 70, none=True)
        s(e.get('group'), w + ' group', 30, none=True)
        if e.get('thumb') is not None:
            pic(e['thumb'], w + ' thumb')
        if e.get('when') is not None and not (isinstance(e['when'], list) and len(e['when']) == 2 and all(WHEN.match(str(t)) for t in e['when']) and e['when'][0] < e['when'][1]):
            say(w, 'when: two UTC moments, 2026-12-09T19:00Z')
        if e.get('chip') is not None and not (isinstance(e['chip'], list) and len(e['chip']) == 2):
            say(w, 'chip: [emoji, words]')
        for m, b in enumerate(rows(e.get('blocks'), w + ' blocks', None, 40)):
            v = f'{w} block {m + 1}'
            t = b.get('t') if isinstance(b, dict) else None
            if isinstance(b, dict) and b.get('title') is not None:
                s(b['title'], v + ' title', 90)
            if t in ('p', 'dev'):
                s(b.get('x'), v, 900, True)
            elif t in ('ul', 'ol', 'req'):
                for x in rows(b.get('items'), v, None):
                    s(x, v, 400)
            elif t == 'lines':
                for x in rows(b.get('rows'), v, {2}):
                    if x[0] not in KINDS:
                        say(v, f'no such kind {x[0]}')
                    s(x[1], v, 400, True)
            elif t == 'imgs':
                for x in rows(b.get('items'), v, {2}):
                    pic(x[0], v)
            elif t == 'items':
                for x in rows(b.get('items'), v, {2, 3}):
                    pic(x[0], v)
                    s(x[1], v, 80)
            elif t == 'table':
                h = rows(b.get('head'), v + ' head', None, 5)
                for r in rows(b.get('rows'), v, {len(h)} if h else None, 120):
                    for x in r:
                        s(x, v, 90)
            elif t in ('maps', 'maplist'):
                for x in rows(b.get('maps'), v, None):
                    s(x, v, 60)
            elif t == 'slower':
                for x in rows(b.get('rows'), v, {2}):
                    s(x[0], v, 60)
                    rows(x[1], v, None)
            elif t == 'steps':
                for x in rows(b.get('steps'), v, {3}):
                    for r in rows(x[2], v, {2}):
                        if r[0] not in KINDS:
                            say(v, f'no such kind {r[0]}')
                        s(r[1], v, 400, True)
            elif t == 'gear':
                for x in rows(b.get('items'), v, {6}):
                    pic(x[0], v)
            elif t == 'skills':
                for g in rows(b.get('groups'), v, {2}):
                    for x in rows(g[1], v, None):
                        if not isinstance(x, dict) or set(x) != {'s', 'who', 'ch', 'notes'} or any(not isinstance(q, list) or len(q) != 4 or q[3] not in ('up', 'down') for q in x['ch']):
                            say(v, f'a skill is {{s, who, ch: [[what, before, after, up|down]], notes}}: {str(x)[:80]}')
            elif t == 'days':
                for d in rows(b.get('days'), v, None):
                    for x in rows(d, v, {2}):
                        pic(x[0], v)
            else:
                say(v, f'no such block: {t}')
    return bad


def message(c):
    """a message of Nexon's Discord, for the guild's bot -> a list of what is wrong"""
    if not isinstance(c, dict) or set(c) != {'id', 'stamp', 'cat', 'title', 'lines'}:
        return ['a message is {id, stamp, cat, title, lines}']
    bad = [] if c['cat'] in ('game', 'events', 'news', 'maint') else ['cat is game, events, news or maint']
    ls = c['lines']
    if not isinstance(ls, list) or not 1 <= len(ls) <= 7 or any(not isinstance(x, list) or len(x) != 2 or not all(isinstance(y, str) for y in x) for x in ls):
        return bad + ['lines: 1 to 7 of ["emoji", "words"]']
    for w, x, most in [('title', c['title'], 45)] + [(f'line {n + 1}', x[1], 220) for n, x in enumerate(ls)]:
        if not isinstance(x, str) or not re.match(r'^[א-ת`"\'*]*[א-ת]', x) or len(x) > most:
            bad.append(f'{w}: opens with a Hebrew word, {most} letters at most')
        elif re.search(r'https?:|[<>@{}\n]|[\u200b\u200e\u200f\u202a-\u202e\u2066-\u2069\u061c]', re.sub(r'<t:\d+:[tTdDfFR]>', '', x)):
            bad.append(f'{w}: no link, tag, mark or line break')
        elif 'אירוע' in x or re.search(r'(?<![א-ת])[בהמולכש]?מזו(?![א-ת])', x):
            bad.append(f'{w}: איוונט, not אירוע; מסוס, not מזו')
    return bad + [f'line {n + 1}: the first part is one emoji' for n, x in enumerate(ls) if not 1 <= len(x[0]) <= 8 or re.search(r'[\w<>@:]', x[0])]


def texts(x):
    if isinstance(x, list):
        return [t for y in x for t in texts(y)]
    if isinstance(x, dict):
        return [t for k, y in x.items() if k not in ('t', 'stamp', 'id') for t in texts(y)]
    return [str(x)] if isinstance(x, (str, int)) and not isinstance(x, bool) else []


def names(c, root):
    """a {Name} with no picture in the data"""
    w = json.loads((root / 'data/world.json').read_text(encoding='utf-8'))
    ok = set(w['maps']) | set(w['mobs']) | set(json.loads((root / 'data/items.json').read_text(encoding='utf-8')))
    bad = [f'banner picture {c["banner"]["pic"]} is not in data/' for _ in [0] if isinstance(c.get('banner'), dict) and isinstance(c['banner'].get('pic'), str) and c['banner']['pic'] not in ok]
    return bad + [f'{{{n}}} is not in data/: write {{{{{n}}}}}' for n in sorted({n for t in texts(c) for n in re.findall(r'(?<!\{)\{([^{}]+)\}(?!\})', t)} - ok)]


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    i = sys.argv[1]
    root = Path(__file__).resolve().parents[1]
    w = root / f'work/{i}.txt'
    if i.startswith('d'):
        c = json.loads((root / f'content/{i}.json').read_text(encoding='utf-8'))
        out = message(c)
        if w.exists() and not out:
            num = lambda t: set(re.findall(r'\d[\d,.:]*\d|\d', t))
            print('numbers of the message that are not in the translation, are they needed?', ', '.join(sorted(num(w.read_text(encoding='utf-8').split('\n', 1)[1]) - num(c['title'] + ' '.join(x[1] for x in c['lines'])))) or 'none')
        print('\n'.join(out) or 'fit to be shown')
        sys.exit(bool(out))
    body = None if w.exists() else json.loads(subprocess.run(['curl', '-sf', f'https://g.nexonstatic.com/maplestory/cms/v1/news/{i}'], capture_output=True, check=True).stdout)['body']
    files = set(w.read_text(encoding='utf-8').split('PICTURES: ', 1)[1].split('\n', 1)[0].split()) if w.exists() else {u.split('/')[-1].split('?')[0] for u in re.findall(r'<img[^>]*src="([^"]*)"', body)}
    try:
        c = json.loads((root / f'content/{i}.json').read_text(encoding='utf-8'))
        out = check(c, files) + names(c, root)
        if w.exists():   # only a question to the translator, never a refusal
            num = lambda t: set(re.findall(r'\d[\d,.]*\d|\d', t))
            lost = sorted(num(w.read_text(encoding='utf-8').split('PICTURES: ', 1)[1].split('\n', 1)[1].replace('[IMG', '\n[IMG').split('Times:')[0]) - num(' '.join(texts(c))), key=len)
            print('numbers of the post that are not in the translation, are they needed?', ', '.join(lost[:60]) or 'none')
    except ValueError as e:
        out = [f'not JSON: {e}']
    print('\n'.join(out) or 'fit to be shown')
    sys.exit(bool(out))
