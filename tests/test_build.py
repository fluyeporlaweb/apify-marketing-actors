import json, os, re, shutil, subprocess, sys, tempfile, unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import build  # noqa: E402

TODAY = "2026-12-02"


def good(**kw):
    st = {"title": "Good Scraper", "public": True, "deprecated": False, "notice": "NONE", "modified": "2026-11-20",
          "users30": 1000, "users": 5000, "rating": 4.6, "reviews": 40, "pricing": "pay per result"}
    st.update(kw)
    return st


class Rules(unittest.TestCase):
    def test_healthy_actor_has_no_problems(self):
        self.assertEqual(build.problems(good(), TODAY), [])

    def test_each_rule(self):
        cases = [({"public": False}, "not public"), ({"deprecated": True}, "deprecated"), ({"notice": "NOTICE"}, "Store notice"),
                 ({"users30": 10}, "users 30d"), ({"reviews": 2, "users30": 300}, "reviews"), ({"rating": 2.0}, "rating"),
                 ({"modified": "2026-08-01"}, "not updated")]
        for kw, text in cases:
            with self.subTest(kw):
                self.assertTrue(any(text in p for p in build.problems(good(**kw), TODAY)))

    def test_popular_actor_with_few_reviews_is_listed(self):
        self.assertEqual(build.problems(good(reviews=1, rating=5.0, users30=800), TODAY), [])

    def test_unfetched_actor_is_a_problem(self):
        self.assertEqual(build.problems(None, TODAY), ["could not be fetched"])


class Short(unittest.TestCase):
    def test_strips_emoji_and_tails(self):
        self.assertEqual(build.short("\U0001F680 Email Verifier & Validator (fast) - cheap", "x"), "Email Verifier & Validator")

    def test_fallback(self):
        self.assertEqual(build.short("\U0001F680", "user/name"), "user/name")


def fixture(root):
    os.makedirs(os.path.join(root, "data"))
    data = {"groups": ["A", "B"], "jobs": [],
            "actors": [{"group": "A", "id": "u/one", "note": "Does one."}, {"group": "A", "id": "u/two", "note": "Does two."},
                       {"group": "B", "id": "u/bad", "note": "Does bad."}]}
    stats = {"u/one": good(title="One Scraper"), "u/two": good(title="Two Scraper"), "u/bad": good(title="Bad", deprecated=True)}
    json.dump(data, open(os.path.join(root, "data/actors.json"), "w"))
    json.dump({"date": "2026-12-01", "stats": stats}, open(os.path.join(root, "data/actors-lock.json"), "w"))
    return data, stats


class EndToEnd(unittest.TestCase):
    def test_offline_build_lists_only_good_actors(self):
        tmp = tempfile.mkdtemp()
        try:
            data, stats = fixture(tmp)
            lock_before = open(os.path.join(tmp, "data/actors-lock.json")).read()
            subprocess.run([sys.executable, os.path.join(ROOT, "build.py"), "--root", tmp, "--offline", "--date", TODAY], check=True,
                           capture_output=True)
            readme = open(os.path.join(tmp, "README.md"), encoding="utf-8").read()
            self.assertIn("apify.com/u/one?fpr=fplw", readme)
            self.assertIn("apify.com/u/two?fpr=fplw", readme)
            self.assertNotIn("apify.com/u/bad", readme)
            self.assertIn("Disclosure", readme)
            for url in re.findall(r"\(https://apify\.com/[^)]+\)", readme):
                self.assertIn("fpr=fplw", url)
            self.assertIn("u/bad", open(os.path.join(tmp, "data/last-run.md"), encoding="utf-8").read())
            self.assertIn("2 Apify Actors", open(os.path.join(tmp, "llms.txt"), encoding="utf-8").read())
            es = open(os.path.join(tmp, "README.es.md"), encoding="utf-8").read()
            self.assertIn("apify.com/u/one?fpr=fplw", es)
            self.assertIn("Aviso", es)
            self.assertEqual(lock_before, open(os.path.join(tmp, "data/actors-lock.json")).read())
        finally:
            shutil.rmtree(tmp)


class Readme(unittest.TestCase):
    def test_internal_anchors_exist(self):
        for f in ("README.md", "README.es.md"):
            with self.subTest(f):
                self.check(open(os.path.join(ROOT, f), encoding="utf-8").read())

    def check(self, text):
        slugs = set()
        for h in re.findall(r"^#{2,3} (.+)$", text, flags=re.M):
            slugs.add(re.sub(r"[^\w\- ]", "", h.lower()).replace(" ", "-"))
        for anchor in re.findall(r"\]\(#([^)]+)\)", text):
            self.assertIn(anchor, slugs)


if __name__ == "__main__":
    unittest.main()
