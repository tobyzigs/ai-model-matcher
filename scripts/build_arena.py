# Builds app/arena.json: the Arena (arena.ai) Text-to-Image category scores for each image model,
# matched to the model names in app/images.json (Artificial Analysis).
# Input: the datasets-server pages saved in data/arena/ (see README, "Arena category scores").
# Usage: python3 -I scripts/build_arena.py   (run from the repo root, after scripts/build_images.py)
import json, glob, re, datetime, sys, os
from urllib.parse import urlparse, parse_qs

CATS = [("overall", "Overall"), ("3d_modeling", "3D"), ("art", "Art"), ("cartoon", "Cartoon"),
        ("commercial_design", "Commercial design"), ("photorealistic", "Photorealistic"),
        ("portraits", "Portraits"), ("text_rendering", "Text in images")]
ORG = {"openai": "OpenAI", "microsoft-ai": "Microsoft AI", "google": "Google", "xai": "xAI", "bytedance": "ByteDance",
       "alibaba": "Alibaba", "bfl": "Black Forest Labs", "luma-ai": "Luma Labs", "recraft": "Recraft", "krea": "Krea",
       "ideogram": "Ideogram", "minimax": "MiniMax", "nvidia": "NVIDIA", "tencent": "Tencent", "reve": "Reve",
       "meta": "Meta", "hidream": "HiDream", "pruna": "Pruna AI", "runway": "Runway", "leonardo-ai": "Leonardo.Ai",
       "zai": "Z AI", "stability-ai": "Stability AI"}
# Arena name -> Artificial Analysis name, where the two sites spell a model differently.
# A value of None means "no match on purpose" (a different version on each site).
ALIAS = {
    "Gemini 3.1 Flash Image (nano-banana-2, Web Search)": "Nano Banana 2 (Gemini 3.1 Flash Image)",
    "Gemini 3.1 Flash-Lite Image (nano-banana-2-lite)": "Nano Banana 2 Lite (Gemini 3.1 Flash Lite Image)",
    "Gemini 3 Pro Image (nano-banana-pro, 2K)": "Nano Banana Pro (Gemini 3 Pro Image)",
    "Gemini 2.5 Flash Image Preview (nano-banana)": "Nano Banana (Gemini 2.5 Flash Image)",
    "MiniMax H3-Image": "H3-Image",
    "Wan 2.6": "Wan 2.6 Image",
    "Wan 2.7 Image": "Wan 2.7",
    "Wan 2.7 Image Pro": "Wan 2.7 Pro",
    "Qwen-Image-2.0-Pro (2026-06-22)": None,
}


def key(s, strip):
    s = s.lower()
    if strip:
        s = re.sub(r"\([^)]*\)", "", s)
    s = s.replace("gpt-image-", "gpt image ").replace("gpt-image", "gpt image")
    s = re.sub(r"^gemini (?=nano)", "", s)
    return " ".join(re.sub(r"[^a-z0-9.\[\]]+", " ", s).split())




class FeedError(Exception):
    pass


def load_pages(folder):
    """Reads the saved datasets-server pages and checks that every page of every query is there."""
    queries = {}  # where clause -> {"total": n, "pages": {offset: rows}}
    for f in sorted(glob.glob(folder + "/*.json")):
        d = json.load(open(f))
        url = (d.get("metadata") or {}).get("sourceURL") or d.get("source_url") or ""
        if isinstance(d.get("rawHtml"), str):  # a saved Firecrawl result
            d = json.loads(d["rawHtml"])
        q = parse_qs(urlparse(url).query)
        if not q.get("where") or not q.get("offset"):
            raise FeedError(f + ": no source URL with where and offset; save the Firecrawl result as is")
        if not isinstance(d.get("rows"), list) or not isinstance(d.get("num_rows_total"), int):
            raise FeedError(f + ": not a datasets-server rows page")
        if not q.get("length"):
            raise FeedError(f + ": source URL has no length")
        e = queries.setdefault(q["where"][0], {"total": d["num_rows_total"], "size": int(q["length"][0]), "pages": {}})
        if e["total"] != d["num_rows_total"] or e["size"] != int(q["length"][0]):
            raise FeedError(f + ": row total or page size changed between pages; save all pages again")
        e["pages"][int(q["offset"][0])] = [r["row"] if "row" in r else r for r in d["rows"]]
    if set(queries) != {'"rank"<=40', '"rank">40'}:
        raise FeedError("expected pages for exactly 2 queries, \"rank\"<=40 and \"rank\">40; found " + ", ".join(sorted(queries)))
    rows = []
    for where, e in queries.items():
        total, size = e["total"], e["size"]
        for off in range(0, total, size):  # every page that must hold rows
            if off not in e["pages"]:
                raise FeedError("%s: page at offset %d is missing" % (where, off))
            want = min(size, total - off)
            if len(e["pages"][off]) != want:
                raise FeedError("%s: page at offset %d has %d rows, expected %d" % (where, off, len(e["pages"][off]), want))
            rows += e["pages"][off]
        for off, pg in e["pages"].items():  # pages past the end are fine only when empty
            if off % size or (off >= total and pg):
                raise FeedError("%s: unexpected page at offset %d" % (where, off))
    return rows


try:
    rows = load_pages("data/arena")
except FeedError as e:
    sys.exit("Stopped, app/arena.json unchanged: " + str(e))
cat_ids = {c for c, _ in CATS}
rows = [r for r in rows if r.get("category") in cat_ids]
dates = {r["leaderboard_publish_date"] for r in rows}
if len(dates) != 1:
    sys.exit("Stopped, app/arena.json unchanged: the 8 categories have different publish dates " + str(sorted(dates)))
pub = dates.pop()
counts = {c: sum(1 for r in rows if r["category"] == c) for c in cat_ids}
if len(set(counts.values())) != 1:
    sys.exit("Stopped, app/arena.json unchanged: categories have different model counts " + str(counts))

models = {}
for r in sorted(rows, key=lambda r: (r["category"] != "overall", r["rank"])):
    m = models.setdefault(r["model_name"], {"n": r["model_name"], "org": ORG.get(r["organization"], r["organization"].replace("-", " ").title()),
                                            "open": (r.get("license") or "Proprietary") != "Proprietary", "s": {}})
    m["s"][r["category"]] = round(r["rating"])
    if r["category"] == "overall":
        m["votes"] = r["vote_count"]

aa_names = [m["name"] for m in json.load(open("app/images.json"))["models"]]
taken = set()
ordered = sorted(models.values(), key=lambda m: -m["s"].get("overall", 0))
for strip in (False, True):  # exact spelling first, then without the setting in brackets
    idx = {}
    for n in aa_names:
        idx.setdefault(key(n, strip), n)
    for m in ordered:
        if "aa" in m:
            continue
        if m["n"] in ALIAS:
            m["aa"] = ALIAS[m["n"]] if ALIAS[m["n"]] in aa_names and ALIAS[m["n"]] not in taken else None
        else:
            hit = idx.get(key(m["n"], strip))
            if hit and hit not in taken:
                m["aa"] = hit
        if m.get("aa"):
            taken.add(m["aa"])
for m in ordered:
    m.setdefault("aa", None)

full = [m for m in ordered if len(m["s"]) == len(CATS)]
if len(full) != len(ordered) or len(full) < 50:
    sys.exit("Stopped, app/arena.json unchanged: %d of %d models have all 8 scores (need all, and at least 50)" % (len(full), len(ordered)))
out = {"updated": datetime.date.today().isoformat(), "published": pub,
       "source": "https://arena.ai/leaderboard/text-to-image",
       "data": "https://huggingface.co/datasets/lmarena-ai/leaderboard-dataset (text_to_image, latest)",
       "cats": [{"id": c, "t": t} for c, t in CATS], "models": ordered}
tmp = "app/arena.json.tmp"
with open(tmp, "w") as fh:
    json.dump(out, fh, separators=(",", ":"))
json.load(open(tmp))  # must read back before it replaces the published file
os.replace(tmp, "app/arena.json")
matched = sum(1 for m in ordered if m["aa"])
print(len(ordered), "models,", matched, "matched to Artificial Analysis names, published", pub)
if "-v" in sys.argv:
    for m in ordered:
        print(("OK " if m["aa"] else "-- ") + m["n"], "->", m["aa"])
