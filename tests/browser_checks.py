# Browser checks for the image project controls. Needs Playwright with Chromium (pip install playwright;
# playwright install chromium). Not part of unittest discovery because of that.
# Run from the repo root: python3 tests/browser_checks.py
# It serves app/ on a local port, then checks, at 390 px and 1300 px wide:
#  1. Keyboard: pressing Enter on the Image generation button keeps focus on that button.
#  2. Keyboard: changing the first radar picker keeps focus on that picker.
#  3. Reload with arena.json missing (404): a saved Best for choice is cleared, the Best for filter and
#     radar are hidden, and the image models still rank by overall quality.
#  4. A feed with a script in a score adds no element to the page.
import asyncio, functools, http.server, json, os, sys, threading
from playwright.async_api import async_playwright

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
APP = os.path.join(ROOT, "app")


def serve():
    class Quiet(http.server.SimpleHTTPRequestHandler):
        def log_message(self, *a):
            pass
    h = functools.partial(Quiet, directory=APP)
    s = http.server.ThreadingHTTPServer(("127.0.0.1", 0), h)
    threading.Thread(target=s.serve_forever, daemon=True).start()
    return s, "http://127.0.0.1:%d/index.html" % s.server_address[1]


async def main():
    srv, url = serve()
    fails = []
    def check(ok, msg):
        print(("ok   " if ok else "FAIL ") + msg)
        if not ok:
            fails.append(msg)
    async with async_playwright() as p:
        b = await p.chromium.launch()
        for w, h in ((390, 844), (1300, 900)):
            ctx = await b.new_context(viewport={"width": w, "height": h})
            await ctx.route("**/fonts.googleapis.com/**", lambda r: r.abort())
            pg = await ctx.new_page()
            errs = []
            pg.on("pageerror", lambda e: errs.append(str(e)))
            await pg.goto(url); await pg.wait_for_selector('[data-p="image"]')
            await pg.focus('[data-p="image"]'); await pg.keyboard.press("Enter"); await pg.wait_for_timeout(200)
            check(await pg.evaluate("document.activeElement.dataset.p") == "image", f"{w}px: focus stays on Image generation")
            sel = pg.locator("#radarpick select").first
            await sel.focus()
            other = await pg.evaluate("[...document.querySelector('#radarpick select').options].map(o=>o.value).filter(Boolean)[5]")
            await sel.select_option(other); await pg.wait_for_timeout(200)
            check(await pg.evaluate("document.activeElement===document.querySelector('#radarpick select')"), f"{w}px: focus stays on the first radar picker")
            await pg.select_option("#bestfor", "art"); await pg.wait_for_timeout(200)
            check("Arena Art" in await pg.locator("#goalnote").inner_text(), f"{w}px: Best for Art ranks by Arena Art")
            await ctx.route("**/arena.json", lambda r: r.fulfill(status=404, body="no"))
            await pg.reload(); await pg.wait_for_selector('[data-p="image"]'); await pg.wait_for_timeout(300)
            note = await pg.locator("#goalnote").inner_text()
            check("Arena Art" not in note and "Best for" not in note, f"{w}px: after a 404 the note no longer claims Arena ranking or mentions Best for")
            check(await pg.locator("#bestforbox").is_hidden(), f"{w}px: after a 404 the Best for filter is hidden")
            check(await pg.locator("#radarpanel").is_hidden(), f"{w}px: after a 404 the radar is hidden")
            check("Elo" in await pg.locator("#body tr").first.inner_text(), f"{w}px: after a 404 image models rank by overall quality (Elo)")
            await ctx.unroute("**/arena.json")
            bad = {"cats": [{"id": "overall", "t": "Overall"}, {"id": "art", "t": "Art"}],
                   "models": [{"n": "Bad", "org": "X", "s": {"overall": "<img id=pwned src=x>", "art": "<b id=pwned2>"}}]}
            await ctx.route("**/arena.json", lambda r: r.fulfill(status=200, content_type="application/json", body=json.dumps(bad)))
            await pg.reload(); await pg.wait_for_selector('[data-p="image"]'); await pg.wait_for_timeout(300)
            check(await pg.locator("#pwned, #pwned2").count() == 0, f"{w}px: markup in a score adds no element")
            check(await pg.locator("#body tr").count() > 5, f"{w}px: base model list still loads with a bad feed")
            check(not errs, f"{w}px: no script errors {errs}")
            await ctx.close()
        await b.close()
    srv.shutdown()
    print("FAILED: %d" % len(fails) if fails else "All browser checks passed")
    sys.exit(1 if fails else 0)

asyncio.run(main())
