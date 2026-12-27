# Spec: project rankings from current evidence, and the free chat list

Status: rules agreed by Claude and ChatGPT on December 26, 2026, at Amanda's request. Level: cross-checked (ChatGPT reviews and merges).
Engineering standard sections that apply: 1, 4, 7, 8, 11, 12, 14, 15, 16. Website guide: does not apply (not a 1801andco.com page).

## Problem

Each project button ranked models by an average of test scores. Most of those scores were kept from earlier weeks, because Artificial Analysis stopped running the tests on new models. On December 21, 2026, only 10 of the 49 models with a current Smarts score could get a finance or email score, and none of the 5 smartest could. New models fell out of the project lists, and old models ranked on old numbers. Free models had no list of their own, and 11 of 12 had no score.

## Solution

Every text project ranks the same way: Smarts tier first, then a current specialist test for that job when enough of the top models have one, then Smarts. Old scores stay on the page, marked, and never rank. Price only breaks ties, and a Best value card shows the cheapest model in the top tier. A new **Best free chat models** button lists the $0 chat models and says which are recommended and which are untested.

## User stories

1. As Amanda, I want each project list to use only current test scores, so that a new model is not hidden behind an old one.
2. As Amanda, I want each list to say how it ranks, so that I know when it is general smarts and not a test for that job.
3. As Amanda, I want quality first and price as the tie-break, with the best-value choice shown separately, so that I can pick either.
4. As Amanda, I want a list of free chat models that tells recommended from untested, so that I can try free models without guessing.
5. As Amanda, I want the Open WebUI Top 20 and Auto to keep working unchanged, so that this change does not touch my chat app.
6. As Amanda, I want inexact score matches flagged, so that I know when a score may belong to a different setting.

## Domain language

- **Smarts:** the Artificial Analysis Intelligence Index (version 5.1.1 on December 26, 2026). Never carried forward.
- **Fresh score:** a score the feed sent in this week's build. The build lists them in each row's `fr`. Not "new", "live", or "current-ish".
- **Older test:** a score that is not fresh: carried forward, or from a test Artificial Analysis lists as legacy (AA-LCR, GDPval-AA, tau2-Bench, GPQA, HLE, Terminal-Bench Hard, SciCode).
- **Specialist score:** the fresh score of the one test a project names. Missing is missing, never 0.
- **Coverage gate:** on when at least 12 of the 20 smartest distinct models that can do the job have the specialist score.
- **Distinct model:** one Artificial Analysis entry (`aa`), however many listings sell it.
- **Tier:** Top = within 10% of the best Smarts score in the list; Strong = within 25%; Fair = the rest; **Unranked** = no Smarts score.
- **Free chat model:** input and output price exactly $0, text in, text out only, and not a router or tool-only model.
- **Recommended (free chat):** tested, with Smarts of 25 or more. **Unranked:** not tested.

## Implementation decisions

- **Build (`scripts/build.py`)** reads the nine Intelligence Index tests the feed sends, writes each row's `fr` list, and keeps carried-forward and legacy scores out of it. The feed's FrontierCode score wins; the saved FrontierCode page fills gaps and is fresh only when saved within 8 days.
- **Matching:** each row records how its scores matched (`mt`: alias, exact, near, sibling, direct). Near and sibling matches and variant listings other than `:free` get `amb` and a **Score match not exact** tag. Variants stay separate rows. The build prints flagged matches and scored models that reached no row.
- **Page (`src/index.html`)**: the rules sit between `RANK-BEGIN` and `RANK-END`, free of page code.
- **Order inside a tier:** specialist score (gate on), then Smarts, then typical cost. A model without the specialist score ranks below the tested models in its tier.
- **Quick, simple questions** is the one value list: Smarts of 25 or more is the top tier, then cheapest.
- **Best value card:** cheapest paid model in the top tier. All candidates are compared in one unit: cost per test task when every one has it, otherwise typical token price.
- **Images and video stay separate:** image projects rank by blind-vote image scores. Graphics and design opens on Arena's Commercial design category and Art on its Art category. Video is named Video understanding and lists only models that watch video.
- **Open WebUI contract:** `rows[].id`, `rows[].ii`, and `meta.updated` keep their meaning and shape. The Top 20 tag, its description, Auto, pins, and AI HQ access are not changed here.
- **No new service, package, or cost.** The weekly task's steps do not change.

| Project | Specialist test | December 26 gate |
| --- | --- | --- |
| Coding | FrontierCode-AA 2.0 | on, 20 of 20 |
| Agents and automations | AutomationBench-AA 1.5 | on, 20 of 20 |
| Long documents and PDFs | GDP.pdf v1.1 | on, 20 of 20 |
| Bookkeeping and finance; Customer replies; Email marketing | Reliability (AA-Omniscience v1.1 accuracy and non-hallucination) | on, 20 of 20 |
| Website design; Social media and ads | MMMU-Pro, image-reading models only | off, 7 of 20 |
| Spreadsheets and data | AA-AnalystAgent | off, 3 of 20 |
| SEO and GEO; Copywriting; Deep thinking; Video understanding | none: general smarts | no gate |
| Quick, simple questions | none: Smarts 25 or more, then cheapest | no gate |

## Acceptance criteria

1. Given a score the feed did not send this week, when a project ranks, then that score is not used, and its cell reads "older test".
2. Given a model with no specialist score, when a project ranks with the gate on, then the model keeps its tier, ranks below the tested models in it, and is never treated as scoring 0.
3. Given 12 of the 20 smartest distinct eligible models with a fresh specialist score, then the gate is on; given 11, then it is off and the list ranks by Smarts and says "general smarts".
4. Given one model sold as 15 listings, then it counts once toward the gate.
5. Given two models in one tier, when the smarter one costs more, then it still ranks first; price orders only equal scores.
6. Given top-tier models that all have a cost per task, then Best value compares cost per task; given one without, then it compares typical token price for all.
7. Given a model with no Smarts score, then it is Unranked, listed last, and hidden while **Only models with test scores** is ticked.
8. Given a free listing priced above $0, a router, a tool-only model, or a model that outputs audio or images, then it is not in the free chat list.
9. Given free chat models, then tested ones scoring 25 or more come first as Recommended, tested ones below 25 next, then Unranked ones newest first; the top card recommends a model only when one scores 25 or more.
10. Given **Smartest, any price**, then the order is Smarts, highest first, as before.
11. Given a near or sibling name match, or a variant listing other than `:free`, then the row is flagged; a dated build never lends scores to another build.
12. Given the build output, then `id`, `ii`, and `meta.updated` read as before, and Smarts is never carried forward.

## Testing decisions

- `tests/test_build.py` runs `scripts/build.py` on hand-made feeds (criteria 1, 2, 11, 12). It catches a legacy or carried score marked fresh, a missing test written as 0, and an unflagged inexact match. It misses name patterns the sites haven't used yet.
- `tests/ranking.test.mjs` runs the page's ranking block (criteria 1 to 9). Expected orders are worked by hand. It misses how the page looks.
- `tests/browser_ranking_checks.py` opens the built page at 390, 820, and 1300 px (criteria 7 to 10, labels, no script errors, no sideways scroll).
- Not tested: Netlify's deploy, and the weekly task's own run.

## Out of scope

- Showing unranked free models in the Open WebUI menu. That changes Amanda's decision in 1801-site ADR 0033 and needs her yes.
- The Top 20 formula, Auto, pins, AI HQ access.
- Any new benchmark source or paid service.

## Decision record

- **Situation:** project formulas ranked on scores that no longer update.
- **Options:** (1) keep per-project averages and drop old inputs, leaving most lists nearly empty; (2) rank every project by Smarts only; (3) one rule for all: Smarts tier, then a fresh specialist test behind a coverage gate.
- **Choice:** 3. It uses the evidence that exists, says when it falls back, and switches a test on or off by itself as coverage changes.
- **Consequences:** three finance-type projects share one order until a better test exists. A project's order can change in a week when a gate flips; the note on the page says which rule is in use.

## Release and rollback

- Merge to `main`; Netlify publishes the push, and the weekly task republishes the Claude artifact on Monday.
- Rollback: revert the merge commit. The Open WebUI menu job reads only `id`, `ii`, and `meta.updated`, which the revert does not change in shape.
