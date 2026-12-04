# Checks scripts/build_arena.py with made-up pages: a complete set publishes; a missing or short page,
# or mixed dates, stops the build and leaves the published app/arena.json as it was.
# Run: python3 -I -m unittest discover -s tests
import json, os, shutil, subprocess, sys, tempfile, unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CATS = ["overall", "3d_modeling", "art", "cartoon", "commercial_design", "photorealistic", "portraits", "text_rendering"]
BASE = "https://datasets-server.huggingface.co/filter?dataset=lmarena-ai/leaderboard-dataset&config=text_to_image&split=latest"


def rows(n=60, date="2026-11-29"):
    out = []
    for c in CATS:
        for i in range(n):
            out.append({"model_name": "Model %d" % i, "organization": "openai", "license": "Proprietary",
                        "rating": 1400 - i, "vote_count": 1000, "rank": i + 1, "category": c,
                        "leaderboard_publish_date": date})
    return out


def pages(all_rows, size=100, offsets=None):
    """Splits rows into the two queries the README lists, as saved Firecrawl results.
    offsets: the offsets to save for each query (default: just the pages that hold rows)."""
    out = {}
    for where, test in (("%22rank%22%3C%3D40", lambda r: r["rank"] <= 40), ("%22rank%22%3E40", lambda r: r["rank"] > 40)):
        q = [r for r in all_rows if test(r)]
        for off in (offsets or range(0, max(len(q), 1), size)):
            body = {"rows": [{"row": r} for r in q[off:off + size]], "num_rows_total": len(q)}
            out["%s-%d" % (where[-4:], off)] = {"rawHtml": json.dumps(body),
                                               "metadata": {"sourceURL": BASE + "&where=" + where + "&offset=%d&length=%d" % (off, size)}}
    return out


class BuildArena(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp()
        os.makedirs(os.path.join(self.dir, "scripts"))
        os.makedirs(os.path.join(self.dir, "app"))
        os.makedirs(os.path.join(self.dir, "data", "arena"))
        shutil.copy(os.path.join(ROOT, "scripts", "build_arena.py"), os.path.join(self.dir, "scripts"))
        json.dump({"models": [{"name": "Model 0"}]}, open(os.path.join(self.dir, "app", "images.json"), "w"))
        open(os.path.join(self.dir, "app", "arena.json"), "w").write('{"old":true}')

    def tearDown(self):
        shutil.rmtree(self.dir)

    def run_build(self, pgs):
        for k, v in pgs.items():
            json.dump(v, open(os.path.join(self.dir, "data", "arena", k + ".json"), "w"))
        return subprocess.run([sys.executable, "-I", "scripts/build_arena.py"], cwd=self.dir, capture_output=True, text=True)

    def published(self):
        return json.load(open(os.path.join(self.dir, "app", "arena.json")))

    def test_complete_pages_publish(self):
        r = self.run_build(pages(rows()))
        self.assertEqual(r.returncode, 0, r.stderr)
        out = self.published()
        self.assertEqual(len(out["models"]), 60)
        self.assertEqual(out["models"][0]["aa"], "Model 0")
        self.assertEqual(set(out["models"][0]["s"]), set(CATS))

    def test_readme_pages_with_empty_trailing_pages_publish(self):
        # 60 models: the rank <= 40 query has 320 rows, the rank > 40 query 160 rows, so its offsets 200 and 300 are empty
        r = self.run_build(pages(rows(), offsets=[0, 100, 200, 300]))
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(len(self.published()["models"]), 60)

    def test_wrong_query_keeps_old_file(self):
        p = pages(rows())
        k = sorted(p)[0]
        p[k]["metadata"]["sourceURL"] = p[k]["metadata"]["sourceURL"].replace("%3C%3D40", "%3C%3D30")
        r = self.run_build(p)
        self.assertNotEqual(r.returncode, 0)
        self.assertEqual(self.published(), {"old": True})

    def test_missing_page_keeps_old_file(self):
        p = pages(rows())
        del p[sorted(k for k in p if k.startswith("3D40"))[1]]
        r = self.run_build(p)
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("missing", r.stderr + r.stdout)
        self.assertEqual(self.published(), {"old": True})

    def test_short_page_keeps_old_file(self):
        p = pages(rows())
        k = sorted(p)[0]
        body = json.loads(p[k]["rawHtml"])
        body["rows"] = body["rows"][:-5]
        p[k]["rawHtml"] = json.dumps(body)
        r = self.run_build(p)
        self.assertNotEqual(r.returncode, 0)
        self.assertEqual(self.published(), {"old": True})

    def test_mixed_dates_keep_old_file(self):
        all_rows = rows()
        all_rows[-1]["leaderboard_publish_date"] = "2026-11-22"
        r = self.run_build(pages(all_rows))
        self.assertNotEqual(r.returncode, 0)
        self.assertEqual(self.published(), {"old": True})

    def test_too_few_models_keep_old_file(self):
        r = self.run_build(pages(rows(n=30)))
        self.assertNotEqual(r.returncode, 0)
        self.assertEqual(self.published(), {"old": True})


if __name__ == "__main__":
    unittest.main()
