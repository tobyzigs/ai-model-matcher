# Builds app/coding.json (FrontierCode-AA 2.0 coding scores) from the Artificial Analysis
# FrontierCode page saved by Firecrawl (formats ["markdown"]) as data/frontiercode.json.
# Usage: python3 -I scripts/build_coding.py [-v]
# Safety: stops, leaving app/coding.json unchanged, if the page is not the FrontierCode page,
# the chart's model count and score count differ, the scores are not in falling order,
# any score is outside 0-100, or fewer than 15 models are found.
import json, os, re, sys, datetime

SRC = 'data/frontiercode.json'
OUT = 'app/coding.json'
URL = 'https://artificialanalysis.ai/evaluations/frontiercode-2-0'


def fail(msg):
    print('build_coding: ' + msg + '; app/coding.json left as it was')
    sys.exit(1)


d = json.load(open(SRC))
md = d.get('markdown') or ''
src = ((d.get('metadata') or {}).get('sourceURL') or (d.get('metadata') or {}).get('url') or '').rstrip('/')
if src != URL:
    fail('saved page is ' + repr(src) + ', not ' + URL)
start = md.find('### FrontierCode-AA 2.0: Score')
if start < 0:
    fail('no "FrontierCode-AA 2.0: Score" chart on the page')
end = md.find('\n###', start + 10)
seg = md[start:end if end > 0 else len(md)]

models = re.findall(r'\[([^\]\n]+)\]\(https://artificialanalysis\.ai/models/([a-z0-9-]+)\)', seg)
vals = re.findall(r'(\d+(?:\.\d+)?)%', re.findall(r'(?:\d+(?:\.\d+)?%){5,}', seg)[-1]) if re.search(r'(?:\d+(?:\.\d+)?%){5,}', seg) else []
vals = [float(v) for v in vals]
if len(models) != len(vals):
    fail('%d models but %d scores in the chart' % (len(models), len(vals)))
if len(models) < 15:
    fail('only %d models in the chart' % len(models))
if any(not 0 <= v <= 100 for v in vals):
    fail('a score is outside 0-100')
if any(b > a for a, b in zip(vals, vals[1:])):
    fail('scores are not in falling order, so names and scores may not line up')

rows, seen = [], set()
for (name, slug), v in zip(models, vals):
    if slug in seen:
        continue  # keep the first (higher) score for a model listed twice
    seen.add(slug)
    rows.append({'slug': slug, 'name': name, 'score': v})

doc = {'updated': datetime.date.today().isoformat(), 'source': URL, 'test': 'FrontierCode-AA 2.0', 'models': rows}
tmp = OUT + '.tmp'
json.dump(doc, open(tmp, 'w'), indent=0)
json.load(open(tmp))
os.replace(tmp, OUT)
print(len(rows), 'models; top:', rows[0]['name'], rows[0]['score'])
if '-v' in sys.argv:
    for r in rows:
        print('  %5.1f  %s  (%s)' % (r['score'], r['name'], r['slug']))
