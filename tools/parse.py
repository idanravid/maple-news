"""Nexon's posts that always come in the same shape, read by rules alone (no AI): the Cash Shop and the maintenance posts.
Every sentence of theirs is looked up in SAY; one that is not there is returned in `unknown`, the only thing a translator is asked for."""
import html
import re
from datetime import datetime, timedelta

IMG = re.compile(r'\[IMG ([^\]]+)\]')


def text(body):
    """the post as plain lines: '#n ' a heading, '- ' a list row, '*' strong, [IMG file]"""
    t = re.sub(r'<img[^>]*src="([^"]*)"[^>]*>', lambda m: '[IMG ' + m[1].split('/')[-1].split('?')[0] + ']', body)
    t = re.sub(r'<(s|del|strike)\b[^>]*>(.*?)</\1>', r'\2', t, flags=re.S)
    t = re.sub(r'<h(\d)[^>]*>', r'\n#\1 ', t)
    t = re.sub(r'<li[^>]*>', '\n- ', t)
    t = re.sub(r'</?(?:strong|b)\b[^>]*>', '*', t)
    t = re.sub(r'<t[dh]\b[^>]*>', '\n| ', t)
    t = re.sub(r'</?(br|p|tr|td|th|ul|div|h\d|table|details|summary)\b[^>]*>', '\n', t)
    t = html.unescape(re.sub('<[^>]+>', '', t))
    t = re.sub(r'\|\s*\n\s*(?=[^|\s])', '| ', t)
    return [x for x in (re.sub(r'\s+', ' ', y).strip() for y in t.split('\n')) if x and x != '-']


# ---------- the Cash Shop ----------
KIND = [('Holiday Mystery Fashion', 'קופסת החג'), ('Black Friday Mystery', 'קופסת Black Friday'), ('Aurora Mystery', 'קופסת Aurora'), ('Fashion Crate', 'קופסת אופנה'), ('Mystery Styles', 'תספורות ופנים'), ('Discounted Regular Store Permit', 'רישיון חנות במבצע'), ('Store Permit', 'רישיון חנות'), ('Stamp Shop', 'חנות הבולים'),
        ('Stamp Deals', 'מבצעי בולים'), ('Skin Color', 'צבע עור'), ('Beauty Essentials', 'חבילת יופי'), ('Convenience Essentials', 'חבילת נוחות'), ('Pet Booster', 'חבילה לחיות מחמד'), ('Equip Covers', 'בגדים ל-10 ימים')]
HEAD = {'Male Hair Styles': 'שיער לגבר', 'Female Hair Styles': 'שיער לאישה', 'Male Face Styles': 'פנים לגבר', 'Female Face Styles': 'פנים לאישה'}
LEGAL = re.compile(r'^(See all the reward rates|MFC items obtained|Players in Belgium|Please note that certain items|The list of items that can be dyed|Join the discussion)')
SAY = [
    (r'^Allows you to open an? (?:holiday-themed|regular) store in which you can list up to (\d+) items at once\. Can be used in fields or the Free Market\.$', r'חנות עם עד `\1` פריטים, בשדות או ב-{{Free Market}}'),
    (r'^If you are attacked or killed by a monster, the store will close\.$', 'החנות נסגרת אם מפלצת תוקפת או הורגת אתכם'),
    (r'^Can be purchased once per world for the discounted price\.$', 'במחיר המבצע אפשר לקנות פעם אחת בכל עולם'),
    (r'^Can be purchased once per world\.$', 'אפשר לקנות פעם אחת בכל עולם'),
    (r'^Can only be purchased with NX\.$', 'קונים רק ב-NX'),
    (r'^Both the package and its contents are untradable\.$', 'החבילה ומה שבתוכה לא עוברים בטרייד'),
    (r'^Contains:$', None),
    (r'^Rewards a permanent (.+?)(?: chair| effect| pet equipment)?\.$', r'נותן {{\1}} לתמיד'),
    (r'^Rewards a (.+?) pet with a (\d+)-day duration\.$', r'נותן חיית מחמד {{\1}} ל-`\2` יום'),
    (r'^Pet duration can be extended with Waters of Life\.$', 'את הזמן של חיית המחמד מאריכים עם {{Water of Life}}'),
    (r'^Pet equipment can only be equipped by an? (.+?) pet\.$', r'מתאים רק לחיית המחמד {{\1}}'),
    (r'^When toggled on, .+ effect will display when stationary\.$', 'כשהאפקט מופעל, הוא מופיע רק כשעומדים במקום'),
    (r'^Coupon is tradable, however the resulting item is Account Bound and can be transferred within the world via the Storage\.$', 'הקופון עובר בטרייד. הפריט עצמו עובר רק בין הדמויות שלכם, דרך {{Storage}}'),
    (r'^Coupon is tradable, however the resulting item is Untradable but can be transferred within the world via the Cash Inventory\.$', 'הקופון עובר בטרייד. הפריט עצמו עובר רק בין הדמויות שלכם, דרך {{Cash Inventory}}'),
    (r'^Coupon is tradable, however the resulting item cannot be traded\.$', 'הקופון עובר בטרייד, הפריט עצמו לא'),
    (r'^(.+?) can be equipped with any weapon\.$', r'{{\1}}: מתאים לכל נשק'),
    (r'^(.+?) can only be equipped with claw weapons\.$', r'{{\1}}: רק עם {{Claw}}'),
    (r'^(.+?) can be equipped with one- or two-handed swords, axes, and blunt weapons, as well as wands and staves\.$', r'{{\1}}: לחרבות, גרזנים, נשק קהה, שרביטים ומטות'),
    (r'^(.+?) can be equipped with one- or two-handed swords, axes, and blunt weapons, as well as daggers, .+$', r'{{\1}}: כמעט לכל נשק'),
    (r'^Acquired by exchanging \(prior to being equipped\) Mystery Fashion Crate rewards\.$', 'מקבלים תמורת בגד מהקופסאות, כל עוד לא לבשתם אותו'),
    (r'^Can be traded between characters on the same account within the same world\.$', 'עוברים בין הדמויות שלכם באותו עולם'),
    (r'^Season (\d+) Aurora Stamps will expire on .+$', r'הבולים של עונה `\1` נמחקים בסוף העונה'),
    (r'^Randomly changes the color of a Dyeable decoration item once\.$', 'צובע פריט פעם אחת בצבע אקראי'),
    (r'^Reverts the color of an item dyed with a Palette .+$', 'מחזיר פריט צבוע לצבע המקורי'),
    (r"^Even if used multiple times, the colors will be changed based on the item's original appearance\.$", 'גם אחרי כמה צביעות, הצבע נקבע לפי המראה המקורי של הפריט'),
    (r'^Special effects and certain weapons will retain their original color even if a Palette is used\.$', 'אפקטים וחלק מכלי הנשק לא נצבעים'),
    (r'^An item must have been equipped or been otherwise made untradable for a Palette to be used on it\.$', 'אפשר לצבוע רק פריט שכבר לבשתם, או שכבר לא עובר בטרייד מסיבה אחרת'),
    (r'^Outfit items that can be recolored with Palettes are marked with the Aurora Badge.+$', 'פריט שאפשר לצבוע מסומן בסמל {{Aurora}}'),
    (r'^Can be used at Henesys Skin-Care to change your skin color to a color of your choice\.$', 'בוחרים צבע עור ב-{{Henesys Skin-Care}}'),
    (r'^The (.+?) contains one random (?:festive )?equip item from the below list:$', 'בכל קופסה פריט אקראי אחד מהרשימה.'),
    (r"^The Mystery Style Coupons can be taken to .+$", 'הקופון משנה תספורת או פנים לסגנון אקראי מהרשימה, ב-{{Hair Salon}} או ב-{{Plastic Surgery}}.'),
    (r'^Exchange your Aurora Stamps for these (?:holiday|Turkey Day)-themed limited-time items in the Aurora Stamp Shop!$', 'פריטים לזמן מוגבל, תמורת {{Aurora Stamps}}.'),
    (r'^Any unwanted items can be traded to other players or exchanged for Aurora Stamps .+$', 'פריט שלא רוצים אפשר להעביר לשחקן אחר, או להחליף ב-{{Aurora Stamps}} בקליק ימני לפני שלובשים אותו.'),
    (r'^\[Update Dec 16\] The current run of the Mystery Fashion Crate has been extended until .+$', 'המכירה הוארכה.'),
    (r'^If you receive items from Mystery Fashion Crates that you do not want, .+$', 'בגד שלא רוצים מהקופסאות מחליפים בבול אחד, בקליק ימני לפני שלובשים. תלבושת של {{Signature Style Collection}} שלא נפתחה שווה `2` בולים.'),
    (r'^When you collect enough stamps, double-click .+$', 'קליק כפול על הבולים בתיק פותח את החנות.'),
    (r'^New skin colors available .+$', None), (r'^Available in Classic World:$', None), (r'^Weapon Cover Restrictions:$', None), (r'^Check out the special outfits .+$', None),
    (r'^With the release of Zenith world, .+ purchasable once per world\.$', None),
    (r'^The 10-day Equip Covers, originally scheduled .+$', 'נשארים במכירה עד הודעה חדשה.'),
]
MON = {m: i + 1 for i, m in enumerate('January February March April May June July August September October November December'.split())}
CUR = {'NX': 'NX', 'Aurora Stamps': 'בולים'}


def say(line, unknown):
    s = line.replace('*', '').strip()
    for rx, he in SAY:
        if re.match(rx, s):
            return re.sub(rx, he, s).replace(', and ', ', ') if he else ''
    unknown.append(s)
    return ''


def when(line, year, maint):
    """'UTC: Wednesday, December 9 (End of Maintenance) - Wednesday, December 23 7:59 AM' -> two UTC moments"""
    out = []
    for part in re.split(r'\s+-\s+', line.replace('*', '').split('UTC:', 1)[1])[:2]:
        m = re.search(r'(\w+) (\d+)(?:, (\d{4}))?\s*(\d+:\d+ [AP]M)?\s*(\((?:End|Start) of Maintenance\))?', part.split(',', 1)[1])
        d = datetime(int(m[3] or year), MON[m[1]], int(m[2]))
        if m[4]:
            h = datetime.strptime(m[4], '%I:%M %p')
            d = d.replace(hour=h.hour, minute=h.minute)
        elif m[5]:
            w = maint.get(d.strftime('%Y-%m-%d'))
            d = w[1 if 'End' in m[5] else 0] if w else d
        if out and d < out[0]:
            d = d.replace(year=d.year + 1)
        out.append(d)
    return [d.strftime('%Y-%m-%dT%H:%MZ') for d in out]


def price(s):
    m = re.match(r'^Price(?: \((\d+)\))?: (.+)$', s)
    if not m:
        return None
    cur = 'Aurora Stamps' if 'Aurora' in m[2] else 'NX'
    n = re.findall(r'[\d,]+', m[2])
    return {'q': int(m[1]) if m[1] else None, 'old': n[0] if len(n) > 1 else None, 'now': n[-1], 'cur': CUR[cur]}


def sale(body, year, maint):
    unknown, legal, secs, s = [], False, [], None
    item = looks = styles = None
    pend = None   # a picture waiting for the item under it
    for raw in text(body):
        ln = raw.replace('*', '').strip()
        if raw.lstrip('*').startswith('#1'):
            name = ln[2:].strip()
            item = looks = styles = pend = None
            if name in ('ONGOING SALES', 'SALES ENDING THIS WEEK') or not name:
                continue
            s = {'id': re.sub(r'\W+', '-', name.lower()).strip('-'), 'title': next((h for k, h in KIND if k in name), name), 'sub': name, 'blocks': []}
            while any(x['id'] == s['id'] for x in secs):
                s['id'] += '-b'
            secs.append(s)
            continue
        if s is None:
            continue
        b = s['blocks']
        if re.match(r'^\**#\d', raw):
            h = re.sub(r'^#\d ', '', ln)
            if h in HEAD:
                styles = {'t': 'items', 'title': HEAD[h], 'items': []}
                b.append(styles)
            else:
                unknown.append(h)
            continue
        if 'UTC:' in ln:
            s['when'] = when(ln, year, maint)
            continue
        if ln == '- Ongoing Sale':
            continue
        m = IMG.match(ln)
        if m:
            rest = ln[m.end():].strip()
            if m[1].startswith(('1100x225', 'in-post')):
                continue
            d = re.match(r'^(.+?)\. (?:All|Both|Item)\b.*Dyeable\.$', rest)
            if d:
                names = [re.sub(r'^and ', '', x.strip()) for x in (d[1].split(', ') if ', ' in d[1] else d[1].split(' and ', 1))]
                names = [x for x in names if x]
                if looks is None:
                    looks = {'t': 'looks', 'items': []}
                    b.append(looks)
                looks['items'].append({'img': m[1], 'names': names})
            elif rest:
                if styles is None:
                    styles = {'t': 'items', 'title': None, 'items': []}
                    b.append(styles)
                styles['items'].append([m[1], rest])
            else:
                pend, item = m[1], None
            continue
        li = raw.startswith('- ')
        ln = ln[2:].strip() if li else ln
        if LEGAL.match(ln):
            legal = True
            continue
        if li and (pr := price(ln)) and item:
            item['prices'].append(pr)
            continue
        if li and ln.startswith('Duration:') and item:
            d = re.search(r'(\d+) days', ln)
            r = re.search(r'resulting item has a (\d+)-day', ln)
            item['dur'] = (f'`{d[1]}` ימים' if d else 'לתמיד') + (f', והפריט עצמו `{r[1]}` ימים' if r else '')
            continue
        strong = li and re.match(r'^- \*+ ?[^*]+\*+ ?(?:\((\d+)-day duration\))?$', raw)
        if strong and item and item.get('pack') is not None:
            item['pack'].append(re.sub(r' \((\d+)-day duration\)$', '', ln))
            continue
        if strong:
            if not b or b[-1]['t'] != 'sale':
                b.append({'t': 'sale', 'items': []})
            item = {'img': pend, 'name': ln, 'prices': [], 'dur': None, 'notes': []}
            pend = None
            b[-1]['items'].append(item)
            continue
        if ln == 'Contains:' and item:
            item['pack'] = []
            continue
        if re.match(r'^[A-Z][a-z]+$', ln):   # a skin colour's name on its own line
            if pend:
                if styles is None:
                    styles = {'t': 'items', 'title': 'צבעים חדשים', 'items': []}
                    b.append(styles)
                styles['items'].append([pend, ln])
                pend = None
            continue
        he = say(ln, unknown)
        if not he:
            continue
        if li and item:
            item['notes'].append(he)
        elif li and looks is not None:
            looks.setdefault('notes', []).append(he)
        else:
            b.append({'t': 'p', 'x': he})
    return [x for x in secs if x['blocks']], sorted(set(unknown)), legal


# ---------- a maintenance ----------
def maintenance(name, body):
    ls = [x.replace('*', '').strip() for x in text(body)]
    j = '\n'.join(ls)
    d = re.search(r'^(?:\w+day), (\w+) (\d+), (\d{4})$', j, re.M)
    t = re.search(r'^P[DS]T \(UTC -(\d)\): (\d+:\d+ [AP]M) - (\d+:\d+ [AP]M)\b', j, re.M)   # -8 in winter, -7 in summer
    day = datetime(int(d[3]), MON[d[1]], int(d[2]))
    a, b = (day + timedelta(hours=x.hour + int(t[1]), minutes=x.minute) for x in (datetime.strptime(v, '%I:%M %p') for v in t.groups()[1:]))
    if b <= a:
        b += timedelta(days=1)
    v = re.search(r'updated to v\.([\d.]+?)\.?$', j, re.M)
    g = re.search(r'extended Cash Shop items in your inventory for (\d+) hours?', j)
    return {'start': a, 'end': b, 'version': v[1] if v else None, 'gift': int(g[1]) if g else None, 'done': 'completed' in name.lower(),
            'shop': 'Cash Shop and Billing' in j and 'game servers' not in j, 'notes': bool(re.search(r'Patch Notes', j))}
