"""SQLite storage for members and monthly bills."""

import os
import sqlite3
from datetime import date, datetime

import config
import core

SCHEMA = """
CREATE TABLE IF NOT EXISTS members (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL UNIQUE COLLATE NOCASE,
    plan TEXT NOT NULL, weight REAL NOT NULL, goal TEXT NOT NULL,
    target_weight REAL NOT NULL DEFAULT 0, height_cm REAL NOT NULL DEFAULT 0,
    phone TEXT NOT NULL DEFAULT '', is_demo INTEGER NOT NULL DEFAULT 0);
CREATE TABLE IF NOT EXISTS bills (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    member_id INTEGER NOT NULL REFERENCES members(id) ON DELETE CASCADE,
    month TEXT NOT NULL, plan TEXT NOT NULL, weight REAL NOT NULL,
    sessions INTEGER NOT NULL, classes INTEGER NOT NULL,
    discount_name TEXT NOT NULL, membership_fee INTEGER NOT NULL,
    pt_fee INTEGER NOT NULL, class_fee INTEGER NOT NULL,
    discount INTEGER NOT NULL, total INTEGER NOT NULL,
    progress_note TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'Pending', method TEXT NOT NULL DEFAULT '',
    paid_date TEXT NOT NULL DEFAULT '', created TEXT NOT NULL,
    is_demo INTEGER NOT NULL DEFAULT 0,
    UNIQUE (member_id, month));
"""

# name, plan, goal, target kg, height cm, phone,
# weights / PT sessions / class passes for 5 months
DEMO = [
    ("Ahmed Raza", "Standard", "Fat loss", 83, 175, "0300-0000001",
     [88.0, 86.5, 85.2, 84.0, 82.8], [1, 1, 2, 2, 2], [4, 4, 6, 4, 4]),
    ("Hamza Khan", "Basic", "Muscle gain", 72, 172, "0300-0000002",
     [62.0, 62.5, 63.2, 63.8, 64.5], [0, 1, 1, 1, 2], [0] * 5),
    ("Bilal Ahmed", "Premium", "Maintain weight", 82, 180, "0300-0000003",
     [82.5, 82.0, 82.3, 82.1, 82.0], [3, 3, 3, 3, 3], [8, 8, 6, 8, 8]),
    ("Ayesha Siddiqui", "Standard", "Fat loss", 60, 162, "0300-0000004",
     [72.0, 71.5, 71.8, 72.2, 72.5], [1, 1, 1, 2, 2], [4, 4, 4, 4, 4]),
    ("Usman Ali", "Premium", "Muscle gain", 85, 178, "0300-0000005",
     [78.0, 79.5, 80.8, 82.0, 83.4], [4, 4, 5, 5, 5], [6, 6, 8, 8, 8]),
    ("Fatima Noor", "Basic", "Fat loss", 58, 160, "0300-0000006",
     [66.0, 65.0, 64.2, 63.0, 62.0], [0, 0, 1, 1, 1], [0] * 5),
    ("Zain Abbas", "Premium", "Fat loss", 95, 182, "0300-0000007",
     [110.0, 107.5, 105.0, 102.0, 100.0], [2, 2, 3, 3, 4], [4, 4, 6, 6, 6]),
    ("Hassan Qureshi", "Standard", "Maintain weight", 75, 176, "0300-0000008",
     [75.0, 75.3, 75.2, 75.0, 75.4], [0, 1, 1, 1, 1], [0, 2, 2, 0, 2]),
]
DEMO_DISCOUNTS = {"Hamza Khan": "Student (10%)", "Fatima Noor": "Student (10%)",
                  "Ayesha Siddiqui": "Couple / Family (15%)"}


class Database:
    """Small wrapper around the SQLite file."""

    def __init__(self, path=None):
        self.path = path or os.path.join(config.data_folder(), "ironhaven.db")
        self.conn = sqlite3.connect(self.path)
        self.conn.row_factory = sqlite3.Row
        self.conn.execute("PRAGMA foreign_keys = ON")
        self.conn.executescript(SCHEMA)

    def close(self):
        self.conn.close()

    # ----------------------------------------------------------- members
    @staticmethod
    def _clean_member(name, plan, weight, goal, target, height, phone):
        return (core.validate_name(name), core.validate_plan(plan),
                core.validate_weight(weight), core.validate_goal(goal),
                core.validate_target(target), core.validate_height(height),
                core.validate_phone(phone))

    def add_member(self, name, plan, weight, goal, target="", height="",
                   phone="", demo=False):
        values = self._clean_member(name, plan, weight, goal, target, height,
                                    phone)
        try:
            with self.conn:
                cur = self.conn.execute(
                    "INSERT INTO members (name, plan, weight, goal, "
                    "target_weight, height_cm, phone, is_demo) "
                    "VALUES (?,?,?,?,?,?,?,?)", values + (int(demo),))
        except sqlite3.IntegrityError:
            raise ValueError("A member with this name already exists.") \
                from None
        return cur.lastrowid

    def update_member(self, member_id, name, plan, weight, goal, target="",
                      height="", phone=""):
        values = self._clean_member(name, plan, weight, goal, target, height,
                                    phone)
        try:
            with self.conn:
                self.conn.execute(
                    "UPDATE members SET name=?, plan=?, weight=?, goal=?, "
                    "target_weight=?, height_cm=?, phone=? WHERE id=?",
                    values + (member_id,))
        except sqlite3.IntegrityError:
            raise ValueError("A member with this name already exists.") \
                from None

    def delete_member(self, member_id):
        with self.conn:
            self.conn.execute("DELETE FROM members WHERE id=?", (member_id,))

    def members(self):
        rows = self.conn.execute(
            "SELECT * FROM members ORDER BY name COLLATE NOCASE").fetchall()
        return [dict(row) for row in rows]

    def get_member(self, member_id):
        row = self.conn.execute(
            "SELECT * FROM members WHERE id=?", (member_id,)).fetchone()
        return dict(row) if row else None

    # ------------------------------------------------------------- bills
    def save_bill(self, member_id, month, plan, weight, sessions, classes,
                  discount_name, demo=False):
        """Create or replace the bill for a member and month.
        A bill that is already paid is never overwritten."""
        member = self.get_member(member_id)
        if member is None:
            raise ValueError("Choose a member first.")
        weight = core.validate_weight(weight)
        costs = core.calculate_costs(plan, sessions, classes, discount_name)
        _ok, note = core.goal_progress(weight, member["goal"],
                                       member["target_weight"])

        old = self.conn.execute(
            "SELECT id, status FROM bills WHERE member_id=? AND month=?",
            (member_id, month)).fetchone()
        if old and old["status"] == "Paid":
            raise ValueError(
                f"{core.month_name(month)} is already paid for this member.")

        row = (member_id, month, plan, weight, int(sessions), int(classes),
               discount_name, costs["membership_fee"], costs["pt_fee"],
               costs["class_fee"], costs["discount"], costs["total"], note,
               datetime.now().strftime("%Y-%m-%d %H:%M:%S"), int(demo))
        with self.conn:
            if old:
                self.conn.execute("DELETE FROM bills WHERE id=?", (old["id"],))
            cur = self.conn.execute(
                "INSERT INTO bills (member_id, month, plan, weight, sessions,"
                " classes, discount_name, membership_fee, pt_fee, class_fee,"
                " discount, total, progress_note, created, is_demo) "
                "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)", row)
            self.conn.execute(
                "UPDATE members SET plan=?, weight=? WHERE id=?",
                (plan, weight, member_id))
        return self.get_bill(cur.lastrowid)

    _BILL_SELECT = ("SELECT b.*, m.name AS member_name, m.phone AS phone, "
                    "m.goal AS goal FROM bills b "
                    "JOIN members m ON m.id = b.member_id ")

    def get_bill(self, bill_id):
        row = self.conn.execute(self._BILL_SELECT + "WHERE b.id=?",
                                (bill_id,)).fetchone()
        return dict(row) if row else None

    def bills(self, member_id=None):
        sql = self._BILL_SELECT
        args = ()
        if member_id is not None:
            sql += "WHERE b.member_id=? "
            args = (member_id,)
        sql += "ORDER BY b.month DESC, m.name COLLATE NOCASE"
        return [dict(row) for row in self.conn.execute(sql, args).fetchall()]

    def mark_paid(self, bill_id, method):
        if method not in config.PAYMENT_METHODS:
            raise ValueError("Choose a payment method.")
        with self.conn:
            self.conn.execute(
                "UPDATE bills SET status='Paid', method=?, paid_date=? "
                "WHERE id=?", (method, date.today().isoformat(), bill_id))

    def mark_unpaid(self, bill_id):
        with self.conn:
            self.conn.execute(
                "UPDATE bills SET status='Pending', method='', paid_date='' "
                "WHERE id=?", (bill_id,))

    # --------------------------------------------------------- sample data
    def has_demo(self):
        return self.conn.execute(
            "SELECT 1 FROM members WHERE is_demo=1 LIMIT 1").fetchone() \
            is not None

    def seed_demo(self, today=None):
        """Add 8 sample members with 5 months of bills (for demos)."""
        today = today or date.today()
        current = core.month_key(today)
        months = [core.shift_month(current, -i) for i in range(4, -1, -1)]
        methods = config.PAYMENT_METHODS
        for index, (name, plan, goal, target, height, phone, weights,
                    sessions, classes) in enumerate(DEMO):
            member_id = self.add_member(name, plan, weights[-1], goal, target,
                                        height, phone, demo=True)
            for step, month in enumerate(months):
                bill = self.save_bill(
                    member_id, month, plan, weights[step], sessions[step],
                    classes[step], DEMO_DISCOUNTS.get(name, "No discount"),
                    demo=True)
                last = step == len(months) - 1
                pending = (last and index >= 5) or (step == 3 and index == 4)
                if not pending:
                    with self.conn:
                        self.conn.execute(
                            "UPDATE bills SET status='Paid', method=?, "
                            "paid_date=? WHERE id=?",
                            (methods[(index + step) % len(methods)],
                             f"{month}-04", bill["id"]))

    def clear_demo(self):
        with self.conn:
            self.conn.execute("DELETE FROM members WHERE is_demo=1")
