# AI Model Matcher

Compare AI models by price per token, context size, parameters, and test scores, and find the cheapest model that does the job. Netlify serves the `app/` folder, and you can install it on a phone from the browser.

## How it updates

A weekly Claude scheduled task ("AI Model Matcher weekly update") refreshes the data:

1. It downloads prices from the OpenRouter model list and scores from Artificial Analysis into `data/or.json` and `data/aa.json`.
2. It saves the Artificial Analysis FrontierCode page to `data/frontiercode.json` and runs `python3 -I scripts/build_coding.py` to refresh `app/coding.json` (live coding scores for about 30 top models). Then `python3 -I scripts/build.py` (run from the repo root) writes `models.json`, which is copied to `app/models.json`.
3. It rechecks subscription tool prices in `app/subs.json` and helper tool prices in `app/tools.json`, and picks up to 10 new tools for `app/notable.json` (New and notable money savers). It also fills `app/trending.json` (Trending on GitHub this week) and checks it with `python3 -I scripts/check_trending.py`; see below.
4. It saves the Artificial Analysis image leaderboard to `data/img.md` and runs `python3 -I scripts/build_images.py` to refresh `app/images.json`.
5. It saves the Arena category scores to `data/arena/` and runs `python3 -I scripts/build_arena.py` to refresh `app/arena.json`; see below.
6. It commits and pushes. Netlify publishes each push.

## Files

- `app/`: the published site (page, data, icons, install files).
- `src/index.html`: the page source, also published as a Claude artifact.
- `scripts/make_app.py src/index.html app/index.html`: builds the installable page from the source.
- `scripts/build_arena.py`: builds `app/arena.json` from the pages saved in `data/arena/`.
- `scripts/check_trending.py`: checks `app/trending.json` (at most 10 repos, every field filled, links that go to github.com). The section stays hidden while the list is empty.
- `scripts/build_coding.py`: builds `app/coding.json` from the saved FrontierCode-AA 2.0 page. It stops and keeps last week's file if the page changed shape (model and score counts differ, scores not in falling order, or fewer than 15 models).
- `scripts/build.py`: builds the model data. It reads the Intelligence Index and the nine tests behind it from the Artificial Analysis feed, and lists in each row's `fr` which scores this week's feed sent. Scores the feed no longer sends are kept from `app/models.json` and shown as older tests; they are never in `fr`, and Smarts is never carried forward. A model with a dated build in its Artificial Analysis name (such as 1214) only matches the OpenRouter model with that same build. Inexact name matches and variant listings are flagged (`amb`), and the script prints them, along with scored models that reached no row.
- Project rankings: see [`docs/specs/rankings.md`](docs/specs/rankings.md). Every text project ranks by Smarts tier, then a fresh specialist test when at least 12 of the 20 smartest models have one, then Smarts. The Open WebUI menu job in `1801-site` reads `rows[].id`, `rows[].ii`, and `meta.updated` from `app/models.json`; keep those three as they are.

## Arena category scores

`app/arena.json` holds each image model's Arena (arena.ai) Text-to-Image score overall and in 7 categories: 3D, Art, Cartoon, Commercial design, Photorealistic, Portraits, and Text in images. The page uses it for the radar chart on the image projects and for the **Best for** filter.

The weekly task's step for it (its prompt holds the same text):

> Arena category scores (app/arena.json): delete the old files in data/arena/. Then save these 8 pages from Arena's public Hugging Face data with Firecrawl scrape (formats ["rawHtml"], maxAge 0), one file each, as data/arena/p1.json to p8.json: `https://datasets-server.huggingface.co/filter?dataset=lmarena-ai/leaderboard-dataset&config=text_to_image&split=latest&where=%22rank%22%3C%3D40&offset=O&length=100` with O = 0, 100, 200, 300, and the same URL with `%3E40` in place of `%3C%3D40` and O = 0, 100, 200, 300 (8 pages in all, p1 to p8; a page with no rows is fine). Run `python3 -I scripts/build_arena.py -v` after `scripts/build_images.py`. If it stops with an error, keep last week's app/arena.json and say so in the final message. Lines starting with "--" are Arena models with no match in app/images.json; they still show on the page with Arena scores only. If one is clearly the same model as an Artificial Analysis name, add it to ALIAS in the script.

Safety checks: the builder stops and leaves the published `app/arena.json` unchanged if a query other than the two listed shows up, any page that should hold rows is missing or short (empty pages past the end are fine), the row totals change between pages, the 8 categories have different publish dates or model counts, any model lacks one of the 8 scores, or there are fewer than 50 models. It writes a temporary file and replaces `app/arena.json` only after the new file reads back. Each saved page must be the Firecrawl result as is, because the builder reads the page's address from it.

How names match: the script first compares names exactly, then without the setting in brackets (such as "(Medium)" or "(max)"), and ALIAS covers names the two sites spell differently. Each Artificial Analysis model takes at most one Arena model, the higher-rated one.

## Trending on GitHub this week

The weekly task's step for `app/trending.json` (its prompt holds the same text):

> Trending on GitHub (app/trending.json): open https://github.com/trending?since=weekly (Firecrawl scrape, formats ["markdown"], maxAge 0). From the repos listed there, take the 10 with the most stars gained this week, on any topic, and skip any that is cracked, pirated, or patched paid software, a license or DRM bypass tool, a keygen, or leaked or decompiled code. Write each with: name (owner/repo), what (max 20 words, plain English), language, license (if shown on the repo), stars_week (as shown, e.g. "+3,214 stars"), stars_week_n (that number as a whole number), stars (total, e.g. "41k"), url ("https://github.com/" + name), early (true when under about 500 total stars or the project calls itself alpha or early stage). Order by stars_week_n, most first. Set "updated" to today and "week" to "Week of <Month D, YYYY>" (the Monday of this week). Run `python3 -I scripts/check_trending.py`; if it reports a problem, fix the file, or keep last week's file and say so in the final message.

Scope: the 10 biggest weekly gains among the repos on GitHub's weekly Trending page (GitHub picks that set of about 25), not every repo on GitHub. The page shows the list in that order, and drops any entry that fails its own checks, so a bad file never stops the rest of the page.

Checks: `python3 -I -m unittest discover -s tests` (the file checker, the Arena builder, and the model build), `node --test tests/*.test.mjs` (the page code with bad feeds, and the ranking rules), `python3 tests/browser_checks.py` (keyboard focus, a missing or bad `arena.json`, at phone and desktop widths), and `python3 tests/browser_ranking_checks.py` (project rankings and the free chat list at phone, tablet, and desktop widths). The browser checks need Playwright with Chromium.
