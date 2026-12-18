"""
Automated tests. Run:  python -m unittest tests -v
A temporary database is used, so your real data is never touched.
"""

import csv
import os
import tempfile
import unittest
from datetime import date

import config
import core
import insights
import invoice
from storage import Database


class TestCosts(unittest.TestCase):
    def test_plans(self):
        for plan, fee in config.MONTHLY_FEES.items():
            self.assertEqual(core.calculate_costs(plan, 0, 0)["total"], fee)

    def test_premium_full_example(self):
        c = core.calculate_costs("Premium", 3, 8)
        self.assertEqual((c["membership_fee"], c["pt_fee"], c["class_fee"],
                          c["total"]), (13000, 14400, 4800, 32200))

    def test_discount_applies_to_membership_only(self):
        c = core.calculate_costs("Standard", 1, 2, "Couple / Family (15%)")
        self.assertEqual(c["discount"], 1350)
        self.assertEqual(c["total"], 9000 + 4800 + 1200 - 1350)

    def test_rules_enforced(self):
        bad = [("Gold", 0, 0), ("Premium", 6, 0), ("Premium", -1, 0),
               ("Premium", "x", 0), ("Premium", "1.5", 0),
               ("Premium", 0, 21), ("Premium", 0, -2), ("Basic", 0, 1)]
        for args in bad:
            with self.subTest(args=args), self.assertRaises(ValueError):
                core.calculate_costs(*args)
        with self.assertRaises(ValueError):
            core.calculate_costs("Premium", 0, 0, "Free")


class TestValidation(unittest.TestCase):
    def test_phone(self):
        self.assertEqual(core.validate_phone("03001234567"), "0300-1234567")
        self.assertEqual(core.validate_phone("+92 300 1234567"), "0300-1234567")
        self.assertEqual(core.validate_phone(""), "")
        for bad in ("12345", "0400-1234567", "abc"):
            with self.assertRaises(ValueError):
                core.validate_phone(bad)
        self.assertEqual(core.phone_international("0300-1234567"), "923001234567")

    def test_names_and_body_values(self):
        self.assertEqual(core.validate_name("  Ahmed   Raza "), "Ahmed Raza")
        for bad in ("", "R2D2", "<b>x</b>"):
            with self.assertRaises(ValueError):
                core.validate_name(bad)
        for bad in ("0", "abc", "nan", "inf", "500"):
            with self.assertRaises(ValueError):
                core.validate_weight(bad)
        self.assertEqual(core.validate_target(""), 0.0)
        self.assertEqual(core.validate_height(""), 0.0)
        self.assertEqual(core.validate_height("175"), 175.0)
        with self.assertRaises(ValueError):
            core.validate_height("90")
        with self.assertRaises(ValueError):
            core.validate_target("5")

    def test_months_and_status(self):
        self.assertEqual(core.shift_month("2026-01", -1), "2025-12")
        self.assertEqual(core.shift_month("2026-12", 1), "2027-01")
        bill = {"month": "2026-12", "status": "Pending"}
        self.assertEqual(core.bill_status(bill, date(2026, 12, 5)), "Pending")
        self.assertEqual(core.bill_status(bill, date(2026, 12, 6)), "Overdue")
        self.assertEqual(core.bill_status(dict(bill, status="Paid"),
                                          date(2027, 5, 1)), "Paid")

    def test_money(self):
        self.assertEqual(core.money(12500), "Rs 12,500")


class TestBodyMetrics(unittest.TestCase):
    def test_bmi(self):
        self.assertAlmostEqual(core.bmi(70, 175), 22.86, places=2)
        self.assertIsNone(core.bmi(70, 0))
        for value, band in [(17, "Underweight"), (22, "Normal"),
                            (27, "Overweight"), (32, "Obese")]:
            self.assertEqual(core.bmi_band(value), band)

    def test_goal_progress(self):
        self.assertIn("to lose", core.goal_progress(85, "Fat loss", 80)[1])
        self.assertIn("reached", core.goal_progress(79, "Fat loss", 80)[1])
        self.assertIn("to gain", core.goal_progress(70, "Muscle gain", 75)[1])
        self.assertIn("reached", core.goal_progress(76, "Muscle gain", 75)[1])
        self.assertTrue(core.goal_progress(81, "Maintain weight", 80)[0])
        self.assertFalse(core.goal_progress(84, "Maintain weight", 80)[0])
        self.assertTrue(core.goal_progress(80, "Fat loss", 0)[0])


class DbCase(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.db = Database(os.path.join(self.tmp.name, "t.db"))
        self.addCleanup(self.db.close)


class TestStorage(DbCase):
    def test_member_crud_and_duplicates(self):
        mid = self.db.add_member("Sara Khan", "Premium", 70, "Fat loss", 65,
                                 165, "03001112223")
        self.assertEqual(self.db.get_member(mid)["phone"], "0300-1112223")
        with self.assertRaises(ValueError):
            self.db.add_member("sara khan", "Basic", 70, "Fat loss")
        self.db.update_member(mid, "Sara K", "Premium", 69, "Fat loss", 65, 165)
        self.assertEqual(self.db.members()[0]["name"], "Sara K")
        self.db.delete_member(mid)
        self.assertEqual(self.db.members(), [])

    def test_bill_lifecycle(self):
        mid = self.db.add_member("Sara Khan", "Premium", 70, "Fat loss", 65)
        bill = self.db.save_bill(mid, "2026-12", "Premium", 72, 2, 4,
                                 "No discount")
        self.assertEqual(bill["total"], 13000 + 9600 + 2400)
        self.assertIn("to lose", bill["progress_note"])
        again = self.db.save_bill(mid, "2026-12", "Premium", 72, 0, 0,
                                  "No discount")
        self.assertEqual(len(self.db.bills()), 1)
        self.assertEqual(again["total"], 13000)
        self.assertEqual(self.db.get_member(mid)["weight"], 72)
        self.db.mark_paid(again["id"], "Easypaisa")
        with self.assertRaises(ValueError):
            self.db.save_bill(mid, "2026-12", "Premium", 72, 1, 0,
                              "No discount")
        self.db.mark_unpaid(again["id"])
        self.assertEqual(self.db.get_bill(again["id"])["status"], "Pending")
        with self.assertRaises(ValueError):
            self.db.mark_paid(again["id"], "Bitcoin")

    def test_delete_removes_bills(self):
        mid = self.db.add_member("Sara Khan", "Basic", 70, "Fat loss")
        self.db.save_bill(mid, "2026-12", "Basic", 70, 0, 0, "No discount")
        self.db.delete_member(mid)
        self.assertEqual(self.db.bills(), [])

    def test_demo_data(self):
        self.db.seed_demo(date(2026, 12, 16))
        self.assertEqual((len(self.db.members()), len(self.db.bills())), (8, 40))
        self.assertTrue(self.db.has_demo())
        self.db.clear_demo()
        self.assertEqual((self.db.members(), self.db.bills()), ([], []))


class TestInsights(DbCase):
    def test_forecast(self):
        self.assertIsNone(insights.forecast_next_cost([]))
        self.assertEqual(insights.forecast_next_cost([9000])["confidence"], "Low")
        steady = insights.forecast_next_cost([9000] * 4)
        self.assertAlmostEqual(steady["forecast"], 9000)
        self.assertEqual(steady["confidence"], "High")
        self.assertGreater(insights.forecast_next_cost(
            [8000, 9000, 10000, 11000])["forecast"], 10000)
        self.assertGreaterEqual(insights.forecast_next_cost(
            [500, 100, 0])["forecast"], 0)

    def test_goal_trend(self):
        f = insights.goal_trend_insight
        self.assertEqual(f(85, "Fat loss", 80, -1.0, 4)[0], "ok")
        self.assertIn("Target in ~5.0", f(85, "Fat loss", 80, -1.0, 4)[1])
        self.assertEqual(f(85, "Fat loss", 80, 0.8, 4)[0], "warn")
        self.assertIn("stalled", f(85, "Fat loss", 80, 0.0, 4)[1])
        self.assertEqual(f(70, "Muscle gain", 75, 0.6, 4)[0], "ok")
        self.assertEqual(f(70, "Muscle gain", 75, -0.6, 4)[0], "warn")
        self.assertIn("Goal reached", f(79, "Fat loss", 80, -1, 4)[1])
        self.assertEqual(f(80, "Maintain weight", 80, 0.2, 4)[0], "ok")
        self.assertEqual(f(80, "Maintain weight", 80, 1.2, 4)[0], "warn")

    def test_build_insights(self):
        member = {"weight": 80, "goal": "Fat loss", "target_weight": 75,
                  "height_cm": 175}
        series = [{"month": f"2026-{m:02d}", "weight": 84 - i, "total": 9000,
                   "pt_fee": 0} for i, m in enumerate((9, 10, 11, 12))]
        text = " ".join(t for _, t in insights.build_insights(member, series))
        self.assertIn("BMI", text)
        self.assertIn("Losing", text)
        self.assertIn("Forecast next month", text)

    def test_club_summary(self):
        today = date(2026, 12, 16)
        self.db.seed_demo(today)
        s = insights.club_summary(self.db.members(), self.db.bills(), today)
        self.assertEqual(s["member_count"], 8)
        self.assertEqual(s["overdue_count"], 4)
        self.assertEqual(s["billed"], s["collected"] + s["pending_amount"])
        self.assertEqual(s["alerts"][0][0], "bad")
        self.assertTrue(any("Ayesha" in t for _, t in s["alerts"]))
        self.assertTrue(any(lv == "ok" and "Ahmed Raza" in t
                            for lv, t in s["alerts"]))
        self.assertGreater(s["forecast_next"], 0)


class TestInvoice(DbCase):
    def make_bill(self, name="Sara Khan", phone="03001112223"):
        mid = self.db.add_member(name, "Premium", 70, "Fat loss", 65, 165, phone)
        return self.db.save_bill(mid, "2026-12", "Premium", 70, 1, 2,
                                 "Student (10%)")

    def test_invoice_content_and_file(self):
        bill = self.make_bill()
        page = invoice.generate_invoice_html(bill)
        self.assertIn(core.money(bill["total"]), page)
        self.assertIn("Student (10%)", page)
        path = invoice.save_invoice(bill, self.tmp.name)
        self.assertTrue(os.path.exists(path))

    def test_html_is_escaped(self):
        bill = dict(self.make_bill(), member_name="<script>x</script>")
        self.assertNotIn("<script>x", invoice.generate_invoice_html(bill))

    def test_whatsapp(self):
        url = invoice.whatsapp_url(self.make_bill())
        self.assertTrue(url.startswith("https://wa.me/923001112223?text="))
        self.assertIsNone(invoice.whatsapp_url(self.make_bill("Ali Raza", "")))

    def test_csv_formula_protection(self):
        bill = dict(self.make_bill(), member_name="=CMD()")
        path = os.path.join(self.tmp.name, "o.csv")
        self.assertEqual(invoice.export_bills_csv(path, [bill]), 1)
        with open(path, newline="", encoding="utf-8-sig") as file:
            row = next(csv.DictReader(file))
        self.assertEqual(row["member_name"], "'=CMD()")


if __name__ == "__main__":
    unittest.main()
