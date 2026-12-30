"""A message Nexon posted only on its Discord, handed over by the guild's bot in the variable MESSAGE: kept in data/messages.json, the last 12.
tools/run.py asks for its Hebrew and puts it in site/messages.json, where the bot reads it."""
import json
import os
import re
from pathlib import Path

F = Path(__file__).resolve().parents[1] / 'data/messages.json'
m = json.loads(os.environ['MESSAGE'])
i, at, text = str(m['id']), str(m['at']), str(m['text']).replace('\r', '').strip()
assert re.fullmatch(r'\d{15,22}', i) and re.fullmatch(r'20\d\d-\d\d-\d\dT[\d:.]+(Z|\+00:00)', at) and 0 < len(text) <= 6000, 'not a message'
d = json.loads(F.read_text(encoding='utf-8')) if F.exists() else {}
d[i] = {'at': at, 'text': text}
d = {k: d[k] for k in sorted(d, key=int)[-12:]}
F.write_text(json.dumps(d, ensure_ascii=False, indent=1) + '\n', encoding='utf-8', newline='\n')
print('message', i)
