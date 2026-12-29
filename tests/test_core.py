"""Run with:  python -m unittest discover -s tests -v"""
import datetime as dt
import os
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
os.environ["FEATURESENSE_DB"] = str(Path(tempfile.mkdtemp()) / "test_users.db")

import pandas as pd  # noqa: E402

from featuresense import auth, data as D, metrics as M, reports  # noqa: E402
from featuresense.insights import generate_insights  # noqa: E402


def make_ctx(df=None, q=None, **kw):
    if df is None:
        df, q = D.load_sample()
    f = M.Filters(df.event_date.min().date(), df.event_date.max().date(), sorted(df.feature_name.unique()), **kw)
    return M.build_ctx(df, q, f, "Sample", "Sample")


class TestMetrics(unittest.TestCase):
    def test_known_sample_numbers(self):
        fs = M.feature_summary(make_ctx().df).set_index("feature_name")
        self.assertEqual(fs.loc["Search", "unique_users"], 328)
        self.assertEqual(fs.loc["Search", "total_usage"], 3794)
        self.assertAlmostEqual(fs.loc["Search", "adoption_pct"], 93.71, places=2)
        self.assertAlmostEqual(fs.loc["Wishlist", "avg_usage_per_user"], 5.02, places=2)

    def test_filters_change_results(self):
        full = make_ctx()
        one = make_ctx(user="U0042")
        self.assertEqual(one.df["user_id"].nunique(), 1)
        self.assertLess(len(one.df), len(full.df))
        high = make_ctx(levels=["High"])
        self.assertTrue((high.df["usage_level"] == "High").all())
        df, q = D.load_sample()
        f = M.Filters(dt.date(2026, 2, 1), dt.date(2026, 2, 28), ["Search"])
        c = M.build_ctx(df, q, f, "Sample", "Sample")
        self.assertEqual(c.df["feature_name"].unique().tolist(), ["Search"])
        self.assertTrue(c.df["event_date"].between("2026-02-01", "2026-03-01").all())

    def test_cohort_matrix(self):
        mat, sizes = M.cohort_retention(make_ctx().df, "M")
        self.assertTrue((mat[0] == 100).all())
        self.assertEqual(int(sizes.sum()), 350)

    def test_insights_have_evidence(self):
        items = generate_insights(make_ctx())
        self.assertTrue(items)
        self.assertTrue(all(i.rule and i.body for i in items))


class TestData(unittest.TestCase):
    def test_cleaning(self):
        raw = pd.DataFrame({"User": ["a", "a", "b", None, "c"], "Feature": ["x", "x", "y", "y", "z"],
                            "Date": ["2026-01-01", "2026-01-01", "bad", "2026-01-02", "2026-01-03"]})
        df, q = D.normalise(raw)
        self.assertEqual(q["duplicates_removed"], 1)
        self.assertEqual(q["invalid_dates"], 1)
        self.assertEqual(len(df), 2)

    def test_missing_columns_and_bad_type(self):
        with self.assertRaises(D.DataError):
            D.normalise(pd.DataFrame({"a": [1]}))
        with self.assertRaises(D.DataError):
            D.read_upload("data.xlsx", b"PK")
        with self.assertRaises(D.DataError):
            D.read_upload("empty.csv", b"")

    def test_semicolon_csv(self):
        raw = D.read_upload("x.csv", b"user_id;feature_name;event_date\nu1;A;2026-01-01\n")
        self.assertEqual(len(D.normalise(raw)[0]), 1)


class TestAuth(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        auth.init_db()

    def test_seeded_login(self):
        u, _ = auth.authenticate("demo", auth.DEMO_PASSWORD)
        self.assertEqual(u["username"], "demo")

    def test_register_and_rules(self):
        self.assertFalse(auth.register("A", "ab", "a@b.co", "Passw0rdX", "Passw0rdX")[0])      # short username
        self.assertFalse(auth.register("A", "alice", "bad", "Passw0rdX", "Passw0rdX")[0])      # bad email
        self.assertFalse(auth.register("A", "alice", "a@b.co", "weak", "weak")[0])             # weak pw
        self.assertTrue(auth.register("Alice", "alice", "alice@example.com", "Passw0rdX", "Passw0rdX")[0])
        self.assertFalse(auth.register("Al", "ALICE", "x@example.com", "Passw0rdX", "Passw0rdX")[0])  # dup
        self.assertIsNotNone(auth.authenticate("alice@example.com", "Passw0rdX")[0])

    def test_password_not_plaintext(self):
        h = auth.hash_password("Secret123")
        self.assertNotIn("Secret123", h)
        self.assertTrue(auth.verify_password("Secret123", h))
        self.assertFalse(auth.verify_password("secret123", h))

    def test_lockout(self):
        auth.register("Bob", "bob", "bob@example.com", "Passw0rdX", "Passw0rdX")
        for _ in range(auth.MAX_FAILED):
            auth.authenticate("bob", "wrong")
        u, msg = auth.authenticate("bob", "Passw0rdX")
        self.assertIsNone(u)
        self.assertIn("Too many", msg)

    def test_change_password_and_admin(self):
        auth.register("Cy", "cyrus", "cy@example.com", "Passw0rdX", "Passw0rdX")
        u, _ = auth.authenticate("cyrus", "Passw0rdX")
        self.assertTrue(auth.change_password(u["id"], "Passw0rdX", "NewPassw0rd1", "NewPassw0rd1")[0])
        self.assertIsNone(auth.authenticate("cyrus", "Passw0rdX")[0])
        admin, _ = auth.authenticate("admin", auth.DEFAULT_ADMIN_PASSWORD)
        self.assertFalse(auth.admin_update(u["id"], admin["id"], role="analyst")[0])   # analysts can't manage
        self.assertTrue(auth.admin_update(admin["id"], u["id"], is_active=False)[0])
        self.assertIsNone(auth.authenticate("cyrus", "NewPassw0rd1")[0])               # deactivated
        self.assertFalse(auth.admin_update(admin["id"], admin["id"], is_active=False)[0])  # self-lockout blocked


class TestReports(unittest.TestCase):
    def test_exports_build(self):
        ctx = make_ctx()
        ins = generate_insights(ctx)
        pdf = reports.build_pdf(ctx, ins, "Title", "Tester")
        self.assertTrue(pdf.startswith(b"%PDF"))
        xlsx = reports.build_excel(ctx, ins, "Tester")
        self.assertTrue(xlsx.startswith(b"PK"))
        sheets = pd.ExcelFile(__import__("io").BytesIO(xlsx)).sheet_names
        self.assertIn("Feature summary", sheets)


if __name__ == "__main__":
    unittest.main()
