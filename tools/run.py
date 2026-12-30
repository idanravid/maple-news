"""The whole of the news, once: Nexon's list is read, the last three posts of each kind are written to site/, and what still needs a
translator is listed in todo.json. No AI here. Run by .github/workflows/update.yml every few minutes; nothing changes when nothing did.

  python tools/run.py            read Nexon and write what changed
  python tools/run.py --all      write every post again
"""
import concurrent.futures as cf
import hashlib
import html
import io
import json
import re
import subprocess
import sys
import tempfile
from datetime import datetime
from pathlib import Path

from PIL import Image, ImageSequence

sys.path.insert(0, str(Path(__file__).parent))
import parse  # noqa: E402
import validate  # noqa: E402

sys.stdout.reconfigure(encoding='utf-8')
ROOT = Path(__file__).resolve().parents[1]
SITE, CONTENT = ROOT / 'site', ROOT / 'content'
CDN = 'https://g.nexonstatic.com'
NEWS = CDN + '/maplestory/cms/v1/news'
KEEP = 3                    # posts of each kind on the front
SINCE = '2026-10-20'        # the grand launch: nothing older is news
BIG = 250 * 1024            # a picture over this is kept small here, the others are shown from Nexon
CATS = [['game', 'עדכוני משחק', '🛠️'], ['sale', 'Cash Shop', '🛍️'], ['events', 'איוונטים', '🎉'], ['news', 'הצצות והודעות', '📣'], ['maint', 'תחזוקות', '🔧']]
RULES = ('sale', 'maint')   # read by parse.py alone
CHANGE = re.compile(r'^- \*?(Resolved|Fixed|Added|Increased|Decreased|Reduced|Adjusted|Lowered|Improved|Updated|Changed|Slightly|Shortened|Removed)\b')
FILE = re.compile(r"^[\w.+'()%-]+\.(png|gif|jpe?g|webp)$", re.I)
ALL = '--all' in sys.argv


def get(u):
    r = subprocess.run(['curl', '-sfL', '--retry', '3', '-m', '90', u], capture_output=True)
    if r.returncode:
        raise OSError(f'{u}: curl {r.returncode}')
    return r.stdout


def load(p, d=None):
    return json.loads(p.read_text(encoding='utf-8')) if p.exists() else d


def dump(p, d):
    """written only when it changed, so a quiet run leaves nothing to commit"""
    t = json.dumps(d, ensure_ascii=False, indent=1) + '\n'
    if not p.exists() or p.read_text(encoding='utf-8') != t:
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(t, encoding='utf-8', newline='\n')


def kind(x, body):
    c = (x.get('category') or '').lower()
    if c == 'sale':
        return 'sale'
    if c == 'events':
        return 'events'
    if c == 'update':
        return 'game' if 'patch notes' in x['name'].lower() else 'news'
    if c == 'maintenance':
        return 'game' if sum(bool(CHANGE.match(s)) for s in parse.text(body)) >= 3 else 'maint'
    return 'news'


def pictures(body):
    m = {}
    for u in re.findall(r'<img[^>]*src="([^"]*)"', body):
        u = html.unescape(u)
        u = u if u.startswith('http') else CDN + u
        if u.startswith(CDN + '/') and FILE.match(u.split('/')[-1].split('?')[0]):
            m[u.split('/')[-1].split('?')[0]] = u
    return m


# ---------- what Nexon has ----------
rows = [x for x in json.loads(get(NEWS)) if x.get('isMSCW') and x['liveDate'][:10] >= SINCE]
rows.sort(key=lambda x: (x['liveDate'], x['id']), reverse=True)
raw, cat = {}, {}
with cf.ThreadPoolExecutor(6) as ex:
    for x, b in zip(rows[:45], ex.map(lambda x: json.loads(get(f"{NEWS}/{x['id']}")), rows[:45])):
        raw[x['id']] = {**x, **b, 'body': b.get('body') or ''}
for i, x in raw.items():
    cat[i] = kind(x, x['body'])
show = [i for k, _, _ in CATS for i in [i for i in raw if cat[i] == k][:KEEP]]
stamp = {i: hashlib.sha256((raw[i]['name'] + '\n' + '\n'.join(parse.text(raw[i]['body']))).encode()).hexdigest()[:12] for i in show}
pics = {i: pictures(raw[i]['body']) for i in raw}
maint = {}
for i, x in raw.items():
    if x['category'] == 'maintenance':
        try:
            maint[i] = parse.maintenance(x['name'], x['body'])
        except (TypeError, AttributeError, KeyError, ValueError) as e:
            print('a maintenance with no times:', i, e)
byday = {m['start'].strftime('%Y-%m-%d'): [m['start'], m['end']] for m in maint.values() if not m['shop']}
iso = lambda d: d.strftime('%Y-%m-%dT%H:%MZ')


def plain(i):
    """the post as Nexon wrote it, in our cards: shown until its translation is in"""
    secs, s, n = [], None, 0
    for ln in parse.text(raw[i]['body']):
        t = ln.replace('*', '').strip()
        h = re.match(r'^#\d (.+)$', t)
        if h or s is None:
            n += 1
            s = {'id': f's{n}', 'title': re.sub(parse.IMG, '', h[1]).strip() if h else 'מה כתוב בפוסט', 'blocks': []}
            secs.append(s)
            if h:
                continue
        if s['title'].upper() == 'TABLE OF CONTENTS':
            continue
        b = s['blocks']
        for f in parse.IMG.findall(t):
            if f in pics[i]:
                b.append({'t': 'imgs', 'items': [[f, '']]})
        t = parse.IMG.sub('', t).strip()
        if not t or t in ('-', '|') or re.match(r'^(Back to Top|TABLE OF CONTENTS)$', t):
            continue
        t = re.sub(r'[{}`]', '', t)
        if t.startswith('- '):
            if b and b[-1]['t'] == 'ul':
                b[-1]['items'].append(t[2:])
            else:
                b.append({'t': 'ul', 'title': None, 'items': [t[2:]]})
        elif t.startswith('|') and b and b[-1].get('cells'):   # a table, its cells in one line
            b[-1]['x'] += ' · ' + t.lstrip('| ')
        elif t.startswith('|'):
            b.append({'t': 'p', 'x': t.lstrip('| '), 'cells': 1})
        else:
            b.append({'t': 'p', 'x': t})
    return [x for x in secs if x['blocks']]


def sale_date(x):
    m = re.search(r'\b([A-Z][a-z]{2})[a-z]*\.? (\d{1,2})\b', x['name'])
    d = datetime.strptime(x['liveDate'][:10], '%Y-%m-%d')
    if m:
        for f in ('%b %d %Y',):
            try:
                e = datetime.strptime(f'{m[1]} {m[2]} {d.year}', f)
                return (e if abs((e - d).days) < 40 else d).strftime('%Y-%m-%d')
            except ValueError:
                pass
    return d.strftime('%Y-%m-%d')


posts, todo = {}, []
for i in show:
    x, k = raw[i], cat[i]
    if k == 'sale':
        secs, unknown, legal = parse.sale(x['body'], int(x['liveDate'][:4]), byday)
        if not secs:
            todo.append({'id': i, 'why': 'the shop post could not be read by the rules', 'stamp': stamp[i]})
            posts[i] = {'cat': k, 'date': sale_date(x), 'title': x['name'], 'line': x.get('summary') or '', 'en': True, 'sections': plain(i)}
            continue
        extra = load(CONTENT / 'say.json', {})
        left = [s for s in unknown if s not in extra]
        for s in unknown:
            if extra.get(s):
                secs[0]['blocks'].append({'t': 'p', 'x': extra[s]})
        if left:
            todo.append({'id': i, 'why': 'sentences', 'stamp': hashlib.sha256('\n'.join(left).encode()).hexdigest()[:12], 'sentences': left})
        others = list(dict.fromkeys(s['title'] for s in secs[1:] if s['title'] != secs[0]['title']))
        posts[i] = {'cat': k, 'date': sale_date(x), 'title': secs[0]['title'] + (' חדשה' if secs[0]['title'].startswith('קופסת') else ''), 'line': 'ועוד: ' + ', '.join(others[:3]) if others else '', 'sections': secs, 'legal': legal}
    elif k == 'maint' and i in maint:
        m = maint[i]
        more = next((j for j in show if cat[j] == 'game' and m['version'] and (load(CONTENT / f'{j}.json', {}) or {}).get('version') == m['version']), None)
        posts[i] = {'cat': k, 'date': iso(m['start'])[:10], 'version': m['version'], 'title': 'תחזוקת Cash Shop' if m['shop'] else f"עדכון לגרסה {m['version']}" if m['version'] else 'תחזוקה',
                    'line': 'המשחק עצמו נשאר פתוח' if m['shop'] else 'השרתים היו סגורים' if m['done'] else 'השרתים ייסגרו', 'more': more,
                    'sections': [{'id': 'm', 'title': 'מתי', 'blocks': [{'t': 'maint', 'start': iso(m['start']), 'end': iso(m['end']), 'done': m['done'], 'shop': m['shop'], 'gift': m['gift']}]}]}
    else:
        c = load(CONTENT / f'{i}.json')
        bad = validate.check(c, set(pics[i])) + validate.names(c, ROOT) if c else None
        if bad:
            print('content', i, 'is not taken:', bad[:5])
            c = None
        if not c or c.get('stamp') != stamp[i]:
            todo.append({'id': i, 'why': 'changed' if c else 'new', 'cat': k, 'stamp': stamp[i]})
        if c:
            posts[i] = {**{a: b for a, b in c.items() if a not in ('id', 'stamp')}, 'cat': k}
        else:
            d = iso(maint[i]['start'])[:10] if i in maint else x['liveDate'][:10]
            posts[i] = {'cat': k, 'date': d, 'title': re.sub(r'^\[[^\]]*\]\s*', '', x['name']), 'line': '', 'en': True, 'fold': len(plain(i)) > 6, 'sections': plain(i)}

# ---------- names: maps, monsters, items ----------
world = load(ROOT / 'data/world.json')
items = load(ROOT / 'data/items.json')
over = load(ROOT / 'data/pictures.json', {})
names = set(re.findall(r'(?<!\{)\{([^{}"\\]+)\}(?!\})', json.dumps([p['sections'] for p in posts.values()] + [p.get('short') for p in posts.values()], ensure_ascii=False)))
for p in posts.values():
    for s in p['sections']:
        if str(s.get('thumb') or '').startswith(('@map:', '@mob:')):
            names.add(s['thumb'].split(':', 1)[1])
        for b in s['blocks']:
            names |= set(b.get('maps') or [])
            if b['t'] == 'slower':
                for r in b['rows']:
                    names |= {r[0], *r[1]}
for p in posts.values():   # the banner of a post with no picture of its own (Idan 18/12)
    if isinstance(p.get('banner'), dict) and p['banner'].get('pic') and not p['banner']['pic'].startswith('@'):
        names.add(p['banner']['pic'])
maps = {n: world['maps'][n] for n in sorted(names) if n in world['maps']}
mobs, its = {}, {}
for n in sorted(names | {m for v in maps.values() for m in v['mobs']}):
    if n in world['mobs']:
        mobs[n] = world['mobs'][n]
    elif n not in maps and n in items:
        o = SITE / f'img/item/{items[n]}.png'
        if not o.exists():
            try:
                d = get(f'https://maplestory.io/api/MCW/1.2/item/{items[n]}/icon')
                Image.open(io.BytesIO(d)).verify()
                o.parent.mkdir(parents=True, exist_ok=True)
                o.write_bytes(d)
            except Exception as e:  # noqa: BLE001 - no picture is no reason to stop the news
                print('no icon', n, e)
        if o.exists():
            its[n] = items[n]


# ---------- pictures ----------
def walk(x, f):
    if isinstance(x, list):
        return [walk(y, f) for y in x]
    if isinstance(x, dict):
        return {k: walk(y, f) for k, y in x.items()}
    return f(x)


every = {n: u for i in reversed(list(raw)) for n, u in pics[i].items()}
used = {}
for i, p in posts.items():
    walk(p, lambda x, i=i: used.setdefault((i, x), pics[i].get(x) or every.get(x)) if isinstance(x, str) and FILE.match(x) else x)
for n, f in over.items():   # a monster whose only picture is in a post
    if n in mobs and f in every:
        used[(0, f)] = every[f]
kept = load(ROOT / 'data/kept.json', {})   # every address already looked at: its small copy here, or null


def keep(u):
    if u in kept and not ALL and (kept[u] is None or (SITE / kept[u]['to']).exists()):
        return
    try:
        d = get(u)
        im = Image.open(io.BytesIO(d))
    except Exception as e:  # noqa: BLE001
        print('no picture', u, e)
        return
    if len(d) <= BIG:
        kept[u] = None
        return
    moves = getattr(im, 'n_frames', 1)
    name = 'img/post/' + u.split('/')[-2] + '-' + u.split('/')[-1].rsplit('.', 1)[0] + '.webp'
    o = SITE / name
    o.parent.mkdir(parents=True, exist_ok=True)
    if moves > 1:
        step, fr = max(1, moves // 36), []
        for j, q in enumerate(ImageSequence.Iterator(im)):
            if j % step == 0:
                q = q.convert('RGBA')
                q.thumbnail((760, 760))
                fr.append(q)
        fr[0].save(o, save_all=True, append_images=fr[1:], duration=max(60, (im.info.get('duration') or 100) * step), loop=0, quality=55)
    else:
        im = im.convert('RGBA')
        im.thumbnail((1100, 1300))
        im.save(o, quality=80)
    kept[u] = {'to': name, 'still': moves == 1}


with cf.ThreadPoolExecutor(6) as ex:
    list(ex.map(keep, sorted({u for u in used.values() if u})))
addr = lambda u: kept[u]['to'] if kept.get(u) else u
for n, f in over.items():
    if n in mobs and f in every:
        mobs[n] = {**mobs[n], 'url': addr(every[f])}
dump(ROOT / 'data/kept.json', dict(sorted(kept.items())))
dump(SITE / 'catalog.json', {'maps': maps, 'mobs': mobs, 'items': its})

# ---------- written ----------
index = {'cats': CATS, 'posts': [], 'now': []}
def rule_banner(p):
    # a maintenance, read by rules: the wrench and how long the servers were down
    for s in p.get('sections') or []:
        for b in s.get('blocks') or []:
            if b.get('t') == 'maint' and b.get('start') and b.get('end'):
                h = round((datetime.fromisoformat(b['end'].replace('Z', '+00:00')) - datetime.fromisoformat(b['start'].replace('Z', '+00:00'))).total_seconds() / 3600)
                shop = 'Cash Shop' in (p.get('title') or '')
                return {'pic': '@k:maint', 'tag': f'ה-Cash Shop סגור {h} שעות' if shop else f'השרתים סגורים {h} שעות', 'dir': None}
    return None


def nexon_cover(r):
    # Nexon's own picture for the post, but not its generic 'news post' banner, which says nothing
    u = r.get('imageThumbnail')
    return None if not u or 'generic-banner' in u else CDN + u


for i in sorted(posts, key=lambda k: (posts[k]['date'], k), reverse=True):
    p = walk(posts[i], lambda x, i=i: addr(used[(i, x)]) if isinstance(x, str) and used.get((i, x)) else x)
    full = {kept[u]['to']: u for (k, _), u in used.items() if k == i and u and kept.get(u) and kept[u]['still']}
    p.update(id=i, url=f"https://www.nexon.com/maplestory/news/{raw[i]['category']}/{i}", full=full or None,
             cover=nexon_cover(raw[i]))   # Idan 18/12: a picture opens a post only when it says something
    if not p['cover'] and not p.get('banner'):
        p['banner'] = rule_banner(p)
    dump(SITE / f'posts/{i}.json', p)
    index['posts'].append({k: p.get(k) for k in ('id', 'cat', 'date', 'title', 'line', 'cover', 'banner', 'version', 'en')})
    for s in p['sections']:
        if s.get('when') and (p['cat'] in ('sale', 'events') or s.get('group') or s.get('now')):
            pic = s.get('thumb') or next((y.get('img') for b in s['blocks'] if b['t'] == 'sale' for y in b['items'] if y.get('img')), None) or next((b['days'][0][0][0] for b in s['blocks'] if b['t'] == 'days'), None)
            key = s.get('sub') or s['title']
            if not any(n['key'] == key for n in index['now']):
                index['now'].append({'key': key, 'post': i, 'sec': s['id'], 'title': s['title'], 'sub': s.get('sub'), 'when': s['when'], 'pic': pic})
dump(SITE / 'index.json', index)
# messages of Nexon's Discord that have no post (tools/message.py): the bot reads their Hebrew in site/messages.json
messages = {f'd{i}': m for i, m in (load(ROOT / 'data/messages.json', {}) or {}).items()}
said = {}
for i, m in messages.items():
    c, st = load(CONTENT / f'{i}.json'), hashlib.sha256(m['text'].encode()).hexdigest()[:12]
    if c and c.get('stamp') == st and not validate.message(c):
        said[i[1:]] = {k: c[k] for k in ('cat', 'title', 'lines')}
    else:
        todo.append({'id': i, 'why': 'message', 'stamp': st})
dump(SITE / 'messages.json', said)
dump(ROOT / 'todo.json', todo)
# the posts to translate, beside the code: the translator needs no network
work = {t['id'] for t in todo if 'sentences' not in t and t['why'] != 'message'}
tell = {t['id'] for t in todo if t['why'] == 'message'}
for f in (ROOT / 'work').glob('*.txt'):
    if f.stem not in {str(x) for x in work | tell}:
        f.unlink()
for i in work:
    t = f"{raw[i]['name']}\n{raw[i]['liveDate'][:10]}\nMAINTENANCES (UTC): {'; '.join(f'{iso(m["start"])} to {iso(m["end"])}' for m in sorted(maint.values(), key=lambda m: m['start'])[-6:] if not m['shop'])}\nNEXON PICTURE: {'its own picture, no banner' if nexon_cover(raw[i]) else 'the generic banner, write a banner'}\nPICTURES: {' '.join(sorted(pics[i]))}\n\n" + '\n'.join(parse.text(raw[i]['body'])) + '\n'
    f = ROOT / f'work/{i}.txt'
    if not f.exists() or f.read_text(encoding='utf-8') != t:
        f.parent.mkdir(exist_ok=True)
        f.write_text(t, encoding='utf-8', newline='\n')
for i in tell:
    f = ROOT / f'work/{i}.txt'
    f.parent.mkdir(exist_ok=True)
    f.write_text(f"{messages[i]['at']}\n\n{messages[i]['text']}\n", encoding='utf-8', newline='\n')
# what this run saw: the guild's bot compares it with Nexon's list every few minutes and starts the next run when they differ
sha = lambda t: hashlib.sha256(t.encode()).hexdigest()[:16]
dump(SITE / 'seen.json', {'list': sha('\n'.join(f"{x['id']}|{x['name']}|{x['liveDate']}" for x in sorted(rows, key=lambda x: -x['id']))), 'since': SINCE, 'posts': {str(i): sha(raw[i]['body']) for i in sorted(show)}})
print('posts', len(posts), {k: [i for i in show if cat[i] == k] for k, _, _ in CATS})
print('names with no picture:', sorted(n for n in names if n not in maps and n not in mobs and n not in its))
print('for the translator:', [(t['id'], t['why']) for t in todo])
