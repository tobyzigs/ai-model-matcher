# Browser checks for the project rankings and the free chat list (docs/specs/rankings.md).
# Needs Playwright with Chromium. Run from the repo root: python3 tests/browser_ranking_checks.py [folder for screenshots]
# It serves app/ on a local port and checks, at phone (390), tablet (820), and desktop (1300) widths:
# each kind of project labels how it ranks, Smartest is still Smarts order, the free chat list holds only
# $0 chat models and marks untested ones Unranked, older scores are marked, and the page has no script
# errors and no sideways page scroll.
import asyncio, functools, http.server, json, os, sys, threading
from playwright.async_api import async_playwright

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
APP = os.path.join(ROOT, "app")
SHOTS = sys.argv[1] if len(sys.argv) > 1 else None


def serve():
    class Quiet(http.server.SimpleHTTPRequestHandler):
        def log_message(self, *a):
            pass
    s = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Quiet, directory=APP))
    threading.Thread(target=s.serve_forever, daemon=True).start()
    return s, "http://127.0.0.1:%d/index.html" % s.server_address[1]


async def main():
    srv, url = serve()
    with open(os.path.join(APP, "models.json")) as f:
        rows = json.load(f)["rows"]
    smartest = max((r for r in rows if isinstance(r.get("ii"), (int, float))), key=lambda r: r["ii"])["model"]
    fails = []

    def check(ok, msg):
        print(("ok   " if ok else "FAIL ") + msg)
        if not ok:
            fails.append(msg)
    async with async_playwright() as p:
        b = await p.chromium.launch()
        for w, h in ((390, 844), (820, 1180), (1300, 900)):
            ctx = await b.new_context(viewport={"width": w, "height": h})
            await ctx.route("**/fonts.googleapis.com/**", lambda r: r.abort())
            pg = await ctx.new_page()
            errs = []
            pg.on("pageerror", lambda e: errs.append(str(e)))
            await pg.goto(url); await pg.wait_for_selector('[data-p="webcode"]')

            async def press(sel):
                await pg.click(sel); await pg.wait_for_timeout(250)
            first = lambda: pg.locator("#body tr").first.inner_text()
            note = lambda: pg.locator("#goalnote").inner_text()

            await press('[data-g="smart"]')
            check(smartest in await first(), f"{w}px: Smartest still opens on the highest Smarts score ({smartest})")
            await press('[data-p="webcode"]')
            check("FrontierCode" in await first() and "Smarts" in await first(), f"{w}px: Coding shows Smarts and FrontierCode on the top row")
            check("FrontierCode-AA 2.0" in await note() and "Price only breaks ties" in await note(), f"{w}px: Coding says how it ranks")
            check("best value: cheapest in the top tier" in (await pg.locator("#picks").inner_text()).lower(), f"{w}px: the Best value card shows")
            check("unranked" not in (await pg.locator("#body").inner_text()).lower(), f"{w}px: unranked models are hidden until asked for")
            await pg.uncheck("#scored"); await pg.wait_for_timeout(250)
            check("unranked" in (await pg.locator("#body tr").last.inner_text()).lower(), f"{w}px: unranked models list last, labeled Unranked")
            await press('[data-p="copy"]')
            check("general smarts" in await note() and "General smarts" in await pg.locator("#head").inner_text(), f"{w}px: Copywriting is labeled general smarts")
            await press('[data-p="finance"]')
            check("Reliability" in await first() and "AA-Omniscience" in await note(), f"{w}px: Finance ranks by current reliability")
            await press('[data-p="sheets"]')
            check("general smarts for now" in await note(), f"{w}px: Spreadsheets falls back and says why")
            await press('[data-p="design"]')
            check(await pg.input_value("#bestfor") == "commercial_design", f"{w}px: Graphics and design opens on Commercial design")
            await press('[data-p="art"]')
            check(await pg.input_value("#bestfor") == "art", f"{w}px: Art opens on the Art category")
            check("Video understanding" in await pg.locator('[data-p="video"]').inner_text(), f"{w}px: the video button says Video understanding")
            await press('[data-g="freechat"]')
            n = await pg.locator("#body tr").count()
            body = await pg.locator("#body").inner_text()
            check(n > 0 and await pg.locator("#body tr:has(.tag.free)").count() == n, f"{w}px: free chat lists {n} models, all tagged Free")
            check("unranked" in body.lower() and "not tested yet" in body, f"{w}px: untested free models are marked Unranked")
            picks = (await pg.locator("#picks").inner_text()).lower()
            rec = any(isinstance(r.get("ii"), (int, float)) and r["ii"] >= 25 and r.get("pin") == 0 and r.get("pout") == 0 for r in rows)
            check(("recommended free chat model" in picks) if rec else ("no recommended free chat model" in picks), f"{w}px: the card only recommends a tested free model scoring 25 or more")
            check("toolcall" not in body and "lyria" not in body.lower() and "openrouter/" not in body, f"{w}px: no tool-only, audio, or router models in free chat")
            await press('[data-g="all"]')
            check(await pg.locator("#body .old").count() > 0, f"{w}px: older scores are marked in the full table")
            over = await pg.evaluate("document.documentElement.scrollWidth-window.innerWidth")
            check(over <= 1, f"{w}px: the page does not scroll sideways (overflow {over}px)")
            check(not errs, f"{w}px: no script errors {errs}")
            if SHOTS:
                await press('[data-p="agents"]'); await pg.screenshot(path=os.path.join(SHOTS, f"agents-{w}.png"))
                await press('[data-g="freechat"]'); await pg.screenshot(path=os.path.join(SHOTS, f"free-{w}.png"))
            await ctx.close()
        await b.close()
    srv.shutdown()
    print("FAILED: %d" % len(fails) if fails else "All ranking browser checks passed")
    sys.exit(1 if fails else 0)

asyncio.run(main())
