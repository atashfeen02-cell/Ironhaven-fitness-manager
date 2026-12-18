"""
IronHaven Fitness Manager - desktop app (Tkinter).

Pages: Dashboard, Billing (live fee calculator), Members, Payments.
Run with:  python app.py
"""

import os
import pathlib
import sys
import tkinter as tk
import webbrowser
from datetime import date
from tkinter import filedialog, messagebox, ttk

import charts
import config
import core
import insights
import invoice
from storage import Database

C = config.COLORS
FONT = ("Segoe UI", 10)
FONT_BOLD = ("Segoe UI", 10, "bold")
SYMBOL = {"ok": "✓", "warn": "⚠", "bad": "●", "info": "•"}
TAG_COLOUR = {"ok": C["ok"], "warn": C["warn"], "bad": C["bad"],
              "info": C["text"]}


def resource_path(name):
    """File next to the script, or inside the PyInstaller bundle."""
    base = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
    return os.path.join(base, name)


def setup_style(root):
    style = ttk.Style(root)
    style.theme_use("clam")
    style.configure(".", font=FONT, background=C["card"])
    style.configure("TCombobox", fieldbackground="white", padding=4)
    style.configure("TSpinbox", fieldbackground="white", padding=4)
    style.map("TCombobox", fieldbackground=[("readonly", "white")],
              background=[("readonly", "white")])
    style.configure("Treeview", rowheight=28, font=FONT, background="white",
                    fieldbackground="white", borderwidth=0)
    style.configure("Treeview.Heading", font=FONT_BOLD, background=C["soft"],
                    foreground=C["text"], relief="flat", padding=6)
    style.map("Treeview", background=[("selected", C["accent"])],
              foreground=[("selected", "white")])
    style.configure("Primary.TButton", background=C["accent"],
                    foreground="white", font=FONT_BOLD, padding=(14, 7),
                    borderwidth=0, focusthickness=0)
    style.map("Primary.TButton",
              background=[("disabled", "#a9d3c0"), ("active", C["accent_dark"])])
    style.configure("Ghost.TButton", background="white", foreground=C["text"],
                    padding=(12, 6), bordercolor=C["line"])
    style.map("Ghost.TButton", background=[("active", C["soft"])],
              foreground=[("disabled", "#a0aba5")])
    style.configure("Danger.TButton", background="white", foreground=C["bad"],
                    padding=(12, 6), bordercolor=C["line"])
    style.map("Danger.TButton", background=[("active", "#fbeceb")])
    root.option_add("*TCombobox*Listbox.font", FONT)


def card(parent, **kwargs):
    return tk.Frame(parent, bg=C["card"], highlightthickness=1,
                    highlightbackground=C["line"], **kwargs)


def heading(parent, text):
    return tk.Label(parent, text=text, font=("Segoe UI", 11, "bold"),
                    fg=C["text"], bg=C["card"])


def make_text(parent, height):
    box = tk.Text(parent, height=height, wrap="word", relief="flat",
                  bg=C["soft"], font=FONT, state="disabled", padx=10, pady=8,
                  cursor="arrow")
    for level, colour in TAG_COLOUR.items():
        box.tag_configure(level, foreground=colour)
    return box


def fill_text(box, items):
    box.configure(state="normal")
    box.delete("1.0", "end")
    for level, text in items:
        box.insert("end", f"{SYMBOL[level]} {text}\n", level)
    box.configure(state="disabled")


def form_row(parent, row, text, widget):
    tk.Label(parent, text=text, font=FONT, fg=C["muted"], bg=C["card"],
             anchor="w").grid(row=row, column=0, sticky="w", pady=4)
    widget.grid(row=row, column=1, sticky="ew", pady=4, padx=(10, 0))


class Page(tk.Frame):
    def __init__(self, parent, app):
        super().__init__(parent, bg=C["bg"])
        self.app, self.db = app, app.db

    def refresh(self):
        pass


# =============================================================== dashboard
class DashboardPage(Page):
    def __init__(self, parent, app):
        super().__init__(parent, app)
        self.summary = None
        for col in range(4):
            self.columnconfigure(col, weight=1, uniform="k")
        self.rowconfigure(1, weight=3)
        self.rowconfigure(2, weight=2)

        self.kpis = []
        specs = [("Billed this month", C["accent"]),
                 ("Collected this month", C["gold"]),
                 ("Outstanding (all months)", C["bad"]),
                 ("Active members", C["sidebar"])]
        for col, (title, colour) in enumerate(specs):
            box = card(self)
            tk.Frame(box, bg=colour, width=5).pack(side="left", fill="y")
            inner = tk.Frame(box, bg=C["card"])
            inner.pack(side="left", fill="both", expand=True, padx=14, pady=10)
            tk.Label(inner, text=title, font=("Segoe UI", 9), fg=C["muted"],
                     bg=C["card"]).pack(anchor="w")
            value = tk.Label(inner, text="-", font=("Segoe UI", 19, "bold"),
                             fg=C["text"], bg=C["card"])
            value.pack(anchor="w")
            sub = tk.Label(inner, text="", font=("Segoe UI", 9),
                           fg=C["muted"], bg=C["card"])
            sub.pack(anchor="w")
            box.grid(row=0, column=col, sticky="nsew",
                     padx=(0 if col == 0 else 5, 0 if col == 3 else 5))
            self.kpis.append((value, sub))

        bars = card(self)
        bars.grid(row=1, column=0, columnspan=2, sticky="nsew", pady=10,
                  padx=(0, 5))
        heading(bars, "Revenue by month").pack(anchor="w", padx=14, pady=(10, 0))
        tk.Label(bars, text="Green = collected, amber = still unpaid",
                 font=("Segoe UI", 9), fg=C["muted"], bg=C["card"]).pack(
            anchor="w", padx=14)
        self.bar_canvas = tk.Canvas(bars, bg="white", highlightthickness=0,
                                    height=150)
        self.bar_canvas.pack(fill="both", expand=True, padx=8, pady=8)
        self.bar_canvas.bind("<Configure>", lambda e: self.draw())

        ring = card(self)
        ring.grid(row=1, column=2, columnspan=2, sticky="nsew", pady=10,
                  padx=(5, 0))
        heading(ring, "Collection status (this month)").pack(
            anchor="w", padx=14, pady=(10, 0))
        self.donut_canvas = tk.Canvas(ring, bg="white", highlightthickness=0,
                                      height=150)
        self.donut_canvas.pack(fill="both", expand=True, padx=8, pady=8)
        self.donut_canvas.bind("<Configure>", lambda e: self.draw())

        alerts = card(self)
        alerts.grid(row=2, column=0, columnspan=3, sticky="nsew", padx=(0, 5))
        heading(alerts, "Smart alerts").pack(anchor="w", padx=14, pady=(10, 4))
        self.alert_box = make_text(alerts, 5)
        self.alert_box.configure(width=10)
        self.alert_box.pack(fill="both", expand=True, padx=12, pady=(0, 12))

        forecast = card(self)
        forecast.grid(row=2, column=3, sticky="nsew", padx=(5, 0))
        heading(forecast, "Forecast: next month").pack(
            anchor="w", padx=14, pady=(10, 0))
        self.forecast_label = tk.Label(
            forecast, text="-", font=("Segoe UI", 19, "bold"),
            fg=C["accent_dark"], bg=C["card"])
        self.forecast_label.pack(anchor="w", padx=14, pady=(8, 0))
        tk.Label(forecast, text="Expected billing across all\nmembers, based on each\nmember's trend", font=("Segoe UI", 9), fg=C["muted"],
                 bg=C["card"], justify="left").pack(anchor="w", padx=14)

        self.welcome = card(self)
        tk.Label(self.welcome, text="Welcome to IronHaven Fitness Manager",
                 font=("Segoe UI", 16, "bold"), fg=C["text"],
                 bg=C["card"]).pack(padx=40, pady=(26, 4))
        tk.Label(self.welcome, justify="center", font=FONT, fg=C["muted"],
                 bg=C["card"], text="Add your members, or load sample data "
                 "to explore\nthe dashboard, goal tracking and fee reminders."
                 ).pack(padx=40)
        row = tk.Frame(self.welcome, bg=C["card"])
        row.pack(pady=22)
        ttk.Button(row, text="Load sample data", style="Primary.TButton",
                   command=app.load_demo).pack(side="left", padx=6)
        ttk.Button(row, text="Add members", style="Ghost.TButton",
                   command=lambda: app.show("Members")).pack(side="left",
                                                              padx=6)

    def refresh(self):
        members, bills = self.db.members(), self.db.bills()
        self.summary = insights.club_summary(members, bills)
        s = self.summary
        values = [
            (core.money(s["billed"]), core.month_name(s["month"])),
            (core.money(s["collected"]), f"{s['collection_rate']:.0f}% of this "
                                         "month's bills"),
            (core.money(s["outstanding"]), f"{s['overdue_count']} overdue"),
            (str(s["member_count"]), "registered"),
        ]
        for (value, sub), (text, note) in zip(self.kpis, values):
            value.configure(text=text)
            sub.configure(text=note)
        self.forecast_label.configure(
            text=core.money(s["forecast_next"]) if bills else "-")
        fill_text(self.alert_box, s["alerts"] or [
            ("ok", "All clear: no overdue payments or weight risks.")])
        self.draw()
        if members:
            self.welcome.place_forget()
        else:
            self.welcome.place(relx=0.5, rely=0.5, anchor="center")
            self.welcome.lift()

    def draw(self):
        s = self.summary
        if not s:
            return
        months = s["monthly"]
        charts.stacked_bars(
            self.bar_canvas, [core.short_month(m) for m, _, _ in months],
            [paid for _, _, paid in months],
            [billed - paid for _, billed, paid in months])
        rate = f"{s['collection_rate']:.0f}%"
        charts.donut(self.donut_canvas, [
            ("Collected", s["paid_amount"], C["ok"]),
            ("Unpaid", s["pending_amount"], C["gold"])], rate, "collected")


# ================================================================= billing
class BillingPage(Page):
    def __init__(self, parent, app):
        super().__init__(parent, app)
        self.bill = None
        self.members = {}
        self.columnconfigure(0, weight=2, uniform="b")
        self.columnconfigure(1, weight=3, uniform="b")
        self.rowconfigure(0, weight=1)

        form = card(self)
        form.grid(row=0, column=0, sticky="nsew", padx=(0, 6))
        heading(form, "Monthly bill").pack(anchor="w", padx=16, pady=(14, 4))
        grid = tk.Frame(form, bg=C["card"])
        grid.pack(fill="x", padx=16)
        grid.columnconfigure(1, weight=1)

        self.v_member = tk.StringVar()
        self.v_month = tk.StringVar()
        self.v_plan = tk.StringVar()
        self.v_weight = tk.StringVar()
        self.v_sessions = tk.StringVar(value="0")
        self.v_classes = tk.StringVar(value="0")
        self.v_discount = tk.StringVar(value="No discount")

        current = core.month_key()
        self.months = {core.month_name(core.shift_month(current, i)):
                       core.shift_month(current, i) for i in (-2, -1, 0, 1)}
        self.v_month.set(core.month_name(current))

        self.cb_member = ttk.Combobox(grid, textvariable=self.v_member,
                                      state="readonly")
        self.sp_classes = ttk.Spinbox(
            grid, from_=0, to=config.MAX_CLASS_PASSES, increment=1,
            format="%.0f", width=8, textvariable=self.v_classes)
        widgets = [
            ("Member", self.cb_member),
            ("Month", ttk.Combobox(grid, textvariable=self.v_month,
                                   values=list(self.months), state="readonly")),
            ("Membership plan", ttk.Combobox(
                grid, textvariable=self.v_plan, state="readonly",
                values=list(config.MONTHLY_FEES))),
            ("Weight (kg)", ttk.Entry(grid, textvariable=self.v_weight)),
            ("Training (sessions/week)", ttk.Spinbox(
                grid, from_=0, to=config.MAX_PT_SESSIONS, increment=1,
                format="%.0f", width=8, textvariable=self.v_sessions)),
            ("Group class passes", self.sp_classes),
            ("Discount", ttk.Combobox(
                grid, textvariable=self.v_discount, state="readonly",
                values=list(config.DISCOUNTS))),
        ]
        for row, (text, widget) in enumerate(widgets):
            form_row(grid, row, text, widget)

        self.cb_member.bind("<<ComboboxSelected>>", self.on_member)
        self.v_plan.trace_add("write", self.on_plan)
        for var in (self.v_month, self.v_weight, self.v_sessions,
                    self.v_classes, self.v_discount):
            var.trace_add("write", self.preview)

        tk.Label(form, text="Tip: results update live as you type.",
                 font=("Segoe UI", 9), fg=C["muted"], bg=C["card"]).pack(
            anchor="w", padx=16, pady=(8, 0))
        buttons = tk.Frame(form, bg=C["card"])
        buttons.pack(fill="x", padx=16, pady=14)
        self.save_btn = ttk.Button(buttons, text="Save bill",
                                   style="Primary.TButton", command=self.save,
                                   state="disabled")
        self.save_btn.pack(side="left")
        ttk.Button(buttons, text="Clear", style="Ghost.TButton",
                   command=self.clear).pack(side="left", padx=8)

        # ---- result card
        result = card(self)
        result.grid(row=0, column=1, sticky="nsew", padx=(6, 0))
        self.title = tk.Label(result, text="Select a member", anchor="w",
                              font=("Segoe UI", 15, "bold"), fg=C["text"],
                              bg=C["card"])
        self.title.pack(fill="x", padx=18, pady=(14, 0))
        self.sub = tk.Label(result, text="", anchor="w", font=FONT,
                            fg=C["muted"], bg=C["card"])
        self.sub.pack(fill="x", padx=18)
        self.hint = tk.Label(result, text="", anchor="w", font=FONT_BOLD,
                             fg=C["bad"], bg=C["card"])
        self.hint.pack(fill="x", padx=18, pady=(4, 0))

        table = tk.Frame(result, bg=C["card"])
        table.pack(fill="x", padx=18, pady=(6, 0))
        table.columnconfigure(1, weight=1)
        self.rows = []
        for i, name in enumerate(["Membership", "Personal training",
                                  "Group class passes", "Discount"]):
            tk.Label(table, text=name, font=FONT, bg=C["card"], fg=C["text"],
                     anchor="w").grid(row=i, column=0, sticky="w", pady=3)
            calc = tk.Label(table, text="", font=FONT, bg=C["card"],
                            fg=C["muted"], anchor="w")
            calc.grid(row=i, column=1, sticky="w", padx=14)
            amount = tk.Label(table, text="-", font=FONT_BOLD, bg=C["card"],
                              fg=C["text"], anchor="e")
            amount.grid(row=i, column=2, sticky="e")
            self.rows.append((calc, amount))
        tk.Frame(result, bg=C["line"], height=1).pack(fill="x", padx=18,
                                                      pady=(8, 0))
        total_row = tk.Frame(result, bg=C["card"])
        total_row.pack(fill="x", padx=18, pady=(6, 0))
        tk.Label(total_row, text="Total", font=("Segoe UI", 12, "bold"),
                 bg=C["card"], fg=C["text"]).pack(side="left")
        self.total = tk.Label(total_row, text="-", font=("Segoe UI", 24, "bold"),
                              bg=C["card"], fg=C["accent_dark"])
        self.total.pack(side="right")
        self.chip = tk.Label(result, text="", font=FONT_BOLD, anchor="w",
                             padx=10, pady=5, bg=C["soft"], fg=C["ok"])
        self.chip.pack(fill="x", padx=18, pady=(6, 6))
        heading(result, "Smart insights").pack(anchor="w", padx=18)
        self.insight_box = make_text(result, 5)
        self.insight_box.pack(fill="both", expand=True, padx=16, pady=(4, 8))

        actions = tk.Frame(result, bg=C["card"])
        actions.pack(fill="x", padx=18, pady=(0, 14))
        self.invoice_btn = ttk.Button(actions, text="Invoice (HTML)",
                                      style="Ghost.TButton", state="disabled",
                                      command=self.open_invoice)
        self.invoice_btn.pack(side="left")
        self.wa_btn = ttk.Button(actions, text="WhatsApp reminder",
                                 style="Ghost.TButton", state="disabled",
                                 command=self.open_whatsapp)
        self.wa_btn.pack(side="left", padx=8)

    # ---- helpers
    def refresh(self):
        self.members = {m["name"]: m for m in self.db.members()}
        self.cb_member.configure(values=list(self.members))
        if self.v_member.get() not in self.members:
            self.clear()

    def current_member(self):
        return self.members.get(self.v_member.get())

    def on_member(self, _event=None):
        m = self.current_member()
        if m:
            self.v_plan.set(m["plan"])
            self.v_weight.set(f"{m['weight']:g}")
            self.preview()

    def on_plan(self, *_):
        if self.v_plan.get() in config.CLASS_PLANS:
            self.sp_classes.configure(state="normal")
        else:
            self.v_classes.set("0")
            self.sp_classes.configure(state="disabled")
        self.preview()

    def clear(self):
        self.v_member.set("")
        for var in (self.v_plan, self.v_weight):
            var.set("")
        self.v_sessions.set("0")
        self.v_classes.set("0")
        self.v_discount.set("No discount")
        self.preview()

    def reset_result(self, hint):
        self.bill = None
        for button in (self.save_btn, self.invoice_btn, self.wa_btn):
            button.configure(state="disabled")
        self.hint.configure(text=hint)
        self.total.configure(text="-")
        self.chip.configure(text="")
        for calc, amount in self.rows:
            calc.configure(text="")
            amount.configure(text="-")
        fill_text(self.insight_box, [])

    def preview(self, *_):
        member = self.current_member()
        if not member:
            self.title.configure(text="Select a member")
            self.sub.configure(text="Pick a member on the left to see the bill.")
            return self.reset_result("")
        self.title.configure(text=member["name"])
        try:
            plan = core.validate_plan(self.v_plan.get())
            weight = core.validate_weight(self.v_weight.get())
            sessions = core.validate_sessions(self.v_sessions.get())
            classes = core.validate_classes(self.v_classes.get(), plan)
            costs = core.calculate_costs(plan, sessions, classes,
                                         self.v_discount.get())
        except ValueError as error:
            return self.reset_result(str(error))

        month = self.months[self.v_month.get()]
        goal, target = member["goal"], member["target_weight"]
        goal_text = f"Goal: {goal}" + (f" ({target:g} kg)" if target else "")
        self.sub.configure(text=f"{plan} plan  |  {weight:g} kg  |  "
                                f"{goal_text}  |  {core.month_name(month)}")
        self.reset_result("")
        self.save_btn.configure(state="normal")
        w = config.WEEKS_PER_MONTH
        data = [
            (f"{plan} plan, monthly", costs["membership_fee"]),
            (f"{sessions} sessions x {w} weeks x "
             f"{core.money(config.PT_RATE_PER_SESSION)}", costs["pt_fee"]),
            (f"{classes} x {core.money(config.CLASS_PASS_FEE)}",
             costs["class_fee"]),
            (self.v_discount.get() if costs["discount"] else "-",
             -costs["discount"]),
        ]
        for (calc, amount), (text, value) in zip(self.rows, data):
            calc.configure(text=text)
            amount.configure(text=core.money(value) if value >= 0
                             else f"- {core.money(-value)}")
        self.total.configure(text=core.money(costs["total"]))
        ok, note = core.goal_progress(weight, goal, target)
        self.chip.configure(text="Progress: " + note,
                            fg=C["ok"] if ok else C["warn"],
                            bg=C["soft"] if ok else "#fdf3e1")

        rows = [b for b in self.db.bills(member["id"]) if b["month"] != month]
        series = insights.series_view(rows) + [{
            "month": month, "weight": weight, "total": costs["total"],
            "pt_fee": costs["pt_fee"]}]
        series.sort(key=lambda r: r["month"])
        fill_text(self.insight_box, insights.build_insights(
            dict(member, weight=weight), series))

    def save(self):
        member = self.current_member()
        try:
            bill = self.db.save_bill(
                member["id"], self.months[self.v_month.get()],
                self.v_plan.get(), self.v_weight.get(), self.v_sessions.get(),
                self.v_classes.get(), self.v_discount.get())
        except ValueError as error:
            return self.app.toast(str(error), "bad")
        self.app.refresh_all()
        self.bill = bill
        self.invoice_btn.configure(state="normal")
        self.wa_btn.configure(state="normal" if bill["phone"] else "disabled")
        self.app.toast(f"Bill saved for {bill['member_name']} "
                       f"({core.money(bill['total'])}).")

    def open_invoice(self):
        self.app.open_invoice(self.bill)

    def open_whatsapp(self):
        self.app.open_whatsapp(self.bill)


# ================================================================= members
class MembersPage(Page):
    def __init__(self, parent, app):
        super().__init__(parent, app)
        self.selected = None
        self.columnconfigure(0, weight=3)
        self.columnconfigure(1, weight=2, minsize=330)
        self.rowconfigure(0, weight=1)

        left = card(self)
        left.grid(row=0, column=0, sticky="nsew", padx=(0, 6))
        top = tk.Frame(left, bg=C["card"])
        top.pack(fill="x", padx=14, pady=(12, 6))
        heading(top, "Members").pack(side="left")
        self.v_search = tk.StringVar()
        self.v_search.trace_add("write", lambda *_: self.refresh())
        ttk.Entry(top, textvariable=self.v_search, width=22).pack(side="right")
        tk.Label(top, text="Search ", font=FONT, fg=C["muted"],
                 bg=C["card"]).pack(side="right")

        body = tk.Frame(left, bg=C["card"])
        body.pack(fill="both", expand=True, padx=14, pady=(0, 14))
        cols = ("name", "plan", "weight", "goal", "bmi", "phone")
        self.tree = ttk.Treeview(body, columns=cols, show="headings",
                                 selectmode="browse")
        for col, text, width in [("name", "Name", 140), ("plan", "Plan", 80),
                                 ("weight", "Weight", 65), ("goal", "Goal", 110),
                                 ("bmi", "BMI", 50), ("phone", "Phone", 105)]:
            self.tree.heading(col, text=text)
            self.tree.column(col, width=width, anchor="w")
        scroll = ttk.Scrollbar(body, command=self.tree.yview)
        scroll.pack(side="right", fill="y")
        self.tree.pack(fill="both", expand=True, side="left")
        self.tree.configure(yscrollcommand=scroll.set)
        self.tree.bind("<<TreeviewSelect>>", self.on_select)

        right = card(self)
        right.grid(row=0, column=1, sticky="nsew", padx=(6, 0))
        self.form_title = heading(right, "New member")
        self.form_title.pack(anchor="w", padx=16, pady=(14, 4))
        grid = tk.Frame(right, bg=C["card"])
        grid.pack(fill="x", padx=16)
        grid.columnconfigure(1, weight=1)
        self.v_name, self.v_phone = tk.StringVar(), tk.StringVar()
        self.v_plan, self.v_weight = tk.StringVar(), tk.StringVar()
        self.v_height, self.v_goal = tk.StringVar(), tk.StringVar()
        self.v_target = tk.StringVar()
        for row, (text, widget) in enumerate([
                ("Full name", ttk.Entry(grid, textvariable=self.v_name)),
                ("Phone (WhatsApp)", ttk.Entry(grid, textvariable=self.v_phone)),
                ("Membership plan", ttk.Combobox(
                    grid, textvariable=self.v_plan, state="readonly",
                    values=list(config.MONTHLY_FEES))),
                ("Weight (kg)", ttk.Entry(grid, textvariable=self.v_weight)),
                ("Height (cm)", ttk.Entry(grid, textvariable=self.v_height)),
                ("Fitness goal", ttk.Combobox(
                    grid, textvariable=self.v_goal, state="readonly",
                    values=list(config.GOALS))),
                ("Target weight (kg)", ttk.Entry(grid, textvariable=self.v_target))]):
            form_row(grid, row, text, widget)
        tk.Label(right, text="Phone format: 0300-1234567. Height and target "
                 "weight are optional;\nthey power the BMI and goal tracking.",
                 font=("Segoe UI", 9), fg=C["muted"], bg=C["card"],
                 justify="left").pack(anchor="w", padx=16, pady=(6, 0))

        buttons = tk.Frame(right, bg=C["card"])
        buttons.pack(fill="x", padx=16, pady=14)
        ttk.Button(buttons, text="Add member", style="Primary.TButton",
                   command=self.add).grid(row=0, column=0, sticky="ew")
        ttk.Button(buttons, text="Save changes", style="Ghost.TButton",
                   command=self.update).grid(row=0, column=1, padx=6,
                                             sticky="ew")
        ttk.Button(buttons, text="Delete", style="Danger.TButton",
                   command=self.delete).grid(row=1, column=0, pady=(6, 0),
                                             sticky="ew")
        ttk.Button(buttons, text="Clear form", style="Ghost.TButton",
                   command=self.clear).grid(row=1, column=1, padx=6, pady=(6, 0),
                                            sticky="ew")
        buttons.columnconfigure((0, 1), weight=1)

    def refresh(self):
        term = self.v_search.get().strip().casefold()
        self.tree.delete(*self.tree.get_children())
        for m in self.db.members():
            if term and term not in m["name"].casefold():
                continue
            value = core.bmi(m["weight"], m["height_cm"])
            self.tree.insert("", "end", iid=str(m["id"]), values=(
                m["name"], m["plan"], f"{m['weight']:g} kg", m["goal"],
                f"{value:.1f}" if value else "-", m["phone"] or "-"))
        if self.selected and self.tree.exists(str(self.selected)):
            self.tree.selection_set(str(self.selected))

    def on_select(self, _event=None):
        selection = self.tree.selection()
        if not selection:
            return
        m = self.db.get_member(int(selection[0]))
        if not m:
            return
        self.selected = m["id"]
        self.form_title.configure(text=f"Edit: {m['name']}")
        self.v_name.set(m["name"])
        self.v_phone.set(m["phone"])
        self.v_plan.set(m["plan"])
        self.v_weight.set(f"{m['weight']:g}")
        self.v_height.set(f"{m['height_cm']:g}" if m["height_cm"] else "")
        self.v_goal.set(m["goal"])
        self.v_target.set(f"{m['target_weight']:g}" if m["target_weight"] else "")

    def clear(self):
        self.selected = None
        self.tree.selection_remove(*self.tree.selection())
        self.form_title.configure(text="New member")
        for var in (self.v_name, self.v_phone, self.v_plan, self.v_weight,
                    self.v_height, self.v_goal, self.v_target):
            var.set("")

    def values(self):
        return (self.v_name.get(), self.v_plan.get(), self.v_weight.get(),
                self.v_goal.get(), self.v_target.get(), self.v_height.get(),
                self.v_phone.get())

    def add(self):
        try:
            self.db.add_member(*self.values())
        except ValueError as error:
            return self.app.toast(str(error), "bad")
        name = self.v_name.get().strip()
        self.clear()
        self.app.refresh_all()
        self.app.toast(f"{name} added.")

    def update(self):
        if self.selected is None:
            return self.app.toast("Select a member in the list first.", "bad")
        try:
            self.db.update_member(self.selected, *self.values())
        except ValueError as error:
            return self.app.toast(str(error), "bad")
        self.app.refresh_all()
        self.app.toast("Changes saved.")

    def delete(self):
        if self.selected is None:
            return self.app.toast("Select a member in the list first.", "bad")
        if messagebox.askyesno(
                "Delete member", "Delete this member and all of their "
                "bills? This cannot be undone."):
            self.db.delete_member(self.selected)
            self.clear()
            self.app.refresh_all()
            self.app.toast("Member deleted.")


# =============================================================== payments
class PaymentsPage(Page):
    def __init__(self, parent, app):
        super().__init__(parent, app)
        self.shown = []
        panel = card(self)
        panel.pack(fill="both", expand=True)
        top = tk.Frame(panel, bg=C["card"])
        top.pack(fill="x", padx=14, pady=(12, 6))
        heading(top, "Payments").pack(side="left")
        self.v_status = tk.StringVar(value="All")
        self.v_month = tk.StringVar(value="All months")
        self.cb_month = ttk.Combobox(top, textvariable=self.v_month,
                                     state="readonly", width=16,
                                     values=["All months"])
        self.cb_month.pack(side="right")
        ttk.Combobox(top, textvariable=self.v_status, state="readonly",
                     width=10, values=["All", "Pending", "Overdue", "Paid"]
                     ).pack(side="right", padx=8)
        for var in (self.v_status, self.v_month):
            var.trace_add("write", lambda *_: self.refresh())

        cols = ("month", "member", "plan", "total", "status", "method", "paid")
        body = tk.Frame(panel, bg=C["card"])
        body.pack(fill="both", expand=True, padx=14)
        self.tree = ttk.Treeview(body, columns=cols, show="headings",
                                 selectmode="browse")
        for col, text, width in [("month", "Month", 110), ("member", "Member", 150),
                                 ("plan", "Plan", 95), ("total", "Total", 95),
                                 ("status", "Status", 80),
                                 ("method", "Method", 110), ("paid", "Paid on", 95)]:
            self.tree.heading(col, text=text)
            self.tree.column(col, width=width, anchor="w")
        self.tree.tag_configure("Overdue", foreground=C["bad"])
        self.tree.tag_configure("Paid", foreground=C["ok"])
        self.tree.tag_configure("Pending", foreground=C["warn"])
        scroll = ttk.Scrollbar(body, command=self.tree.yview)
        scroll.pack(side="right", fill="y")
        self.tree.pack(fill="both", expand=True, side="left")
        self.tree.configure(yscrollcommand=scroll.set)

        self.summary = tk.Label(panel, text="", font=FONT, fg=C["muted"],
                                bg=C["card"], anchor="w")
        self.summary.pack(fill="x", padx=16, pady=(8, 0))
        actions = tk.Frame(panel, bg=C["card"])
        actions.pack(fill="x", padx=14, pady=12)
        self.v_method = tk.StringVar(value=config.PAYMENT_METHODS[0])
        ttk.Combobox(actions, textvariable=self.v_method, width=13,
                     state="readonly", values=list(config.PAYMENT_METHODS)
                     ).pack(side="left")
        ttk.Button(actions, text="Mark paid", style="Primary.TButton",
                   command=self.mark_paid).pack(side="left", padx=6)
        for text, command in [("Mark unpaid", self.mark_unpaid),
                              ("Invoice", self.invoice),
                              ("WhatsApp reminder", self.whatsapp),
                              ("Export CSV", self.export)]:
            ttk.Button(actions, text=text, style="Ghost.TButton",
                       command=command).pack(side="left", padx=3)

    def refresh(self):
        bills = self.db.bills()
        months = sorted({b["month"] for b in bills}, reverse=True)
        self.cb_month.configure(values=["All months"] + [
            core.month_name(m) for m in months])
        status, month = self.v_status.get(), self.v_month.get()
        self.tree.delete(*self.tree.get_children())
        self.shown = []
        for b in bills:
            st = core.bill_status(b)
            if status != "All" and st != status:
                continue
            if month != "All months" and core.month_name(b["month"]) != month:
                continue
            self.shown.append(b)
            self.tree.insert("", "end", iid=str(b["id"]), tags=(st,), values=(
                core.month_name(b["month"]), b["member_name"], b["plan"],
                core.money(b["total"]), st, b["method"] or "-",
                b["paid_date"] or "-"))
        total = sum(b["total"] for b in self.shown)
        paid = sum(b["total"] for b in self.shown if b["status"] == "Paid")
        self.summary.configure(
            text=f"{len(self.shown)} bills  |  Billed {core.money(total)}  |  "
                 f"Collected {core.money(paid)}  |  "
                 f"Outstanding {core.money(total - paid)}")

    def selected_bill(self):
        selection = self.tree.selection()
        if not selection:
            self.app.toast("Select a bill in the list first.", "bad")
            return None
        return self.db.get_bill(int(selection[0]))

    def mark_paid(self):
        bill = self.selected_bill()
        if bill:
            self.db.mark_paid(bill["id"], self.v_method.get())
            self.app.refresh_all()
            self.app.toast(f"{bill['member_name']}: payment recorded "
                           f"({self.v_method.get()}).")

    def mark_unpaid(self):
        bill = self.selected_bill()
        if bill:
            self.db.mark_unpaid(bill["id"])
            self.app.refresh_all()
            self.app.toast("Marked as unpaid.")

    def invoice(self):
        bill = self.selected_bill()
        if bill:
            self.app.open_invoice(bill)

    def whatsapp(self):
        bill = self.selected_bill()
        if bill:
            self.app.open_whatsapp(bill)

    def export(self):
        if not self.shown:
            return self.app.toast("There are no bills to export.", "bad")
        path = filedialog.asksaveasfilename(
            title="Export payments", defaultextension=".csv",
            initialfile="KJA_payments.csv", filetypes=[("CSV file", "*.csv")])
        if path:
            try:
                count = invoice.export_bills_csv(path, self.shown)
            except OSError as error:
                return self.app.toast(f"Could not save: {error}", "bad")
            self.app.toast(f"Exported {count} bills to CSV.")


# ==================================================================== app
class App:
    NAV = [("Dashboard", "▦"), ("Billing", "₨"), ("Members", "☻"),
           ("Payments", "✔")]

    def __init__(self, root, db=None):
        self.root = root
        self.db = db or Database()
        self.toast_job = None
        root.title(config.APP_NAME)
        root.configure(bg=C["bg"])
        try:
            root.iconbitmap(resource_path(os.path.join("assets", "icon.ico")))
        except tk.TclError:
            pass
        setup_style(root)

        side = tk.Frame(root, bg=C["sidebar"], width=205)
        side.pack(side="left", fill="y")
        side.pack_propagate(False)
        tk.Label(side, text="🏋", font=("Segoe UI Emoji", 26), bg=C["sidebar"],
                 fg="white").pack(pady=(18, 0))
        tk.Label(side, text="\n".join(config.CLUB_LINES),
                 font=("Segoe UI", 12, "bold"), bg=C["sidebar"], fg=C["accent"],
                 justify="center").pack()
        tk.Label(side, text=f"Manager v{config.APP_VERSION}",
                 font=("Segoe UI", 9), bg=C["sidebar"], fg="#8fb8a6").pack(
            pady=(2, 18))
        self.nav = {}
        for name, icon in self.NAV:
            self.nav[name] = self.nav_item(side, name, icon)
        self.demo_btn = tk.Label(side, font=("Segoe UI", 9), cursor="hand2",
                                 bg=C["sidebar"], fg="#8fb8a6")
        self.demo_btn.pack(side="bottom", pady=14)
        self.demo_btn.bind("<Button-1>", lambda e: self.toggle_demo())

        main = tk.Frame(root, bg=C["bg"])
        main.pack(side="left", fill="both", expand=True, padx=16, pady=(12, 6))
        top = tk.Frame(main, bg=C["bg"])
        top.pack(fill="x", pady=(0, 10))
        self.page_title = tk.Label(top, font=("Segoe UI", 18, "bold"),
                                   bg=C["bg"], fg=C["text"])
        self.page_title.pack(side="left")
        tk.Label(top, text=date.today().strftime("%A, %d %B %Y") + "  |  "
                 + config.CLUB_CITY, font=FONT, bg=C["bg"], fg=C["muted"]
                 ).pack(side="right")
        content = tk.Frame(main, bg=C["bg"])
        content.pack(fill="both", expand=True)
        content.rowconfigure(0, weight=1)
        content.columnconfigure(0, weight=1)
        self.toast_label = tk.Label(main, text="", anchor="w", font=FONT_BOLD,
                                    bg=C["bg"], fg=C["ok"])
        self.toast_label.pack(fill="x", pady=(6, 0))

        self.pages = {}
        for name, cls in [("Dashboard", DashboardPage), ("Billing", BillingPage),
                          ("Members", MembersPage),
                          ("Payments", PaymentsPage)]:
            page = cls(content, self)
            page.grid(row=0, column=0, sticky="nsew")
            self.pages[name] = page
        self.current = "Dashboard"
        self.refresh_all()
        self.show("Dashboard")

    def nav_item(self, parent, name, icon):
        row = tk.Frame(parent, bg=C["sidebar"], cursor="hand2")
        row.pack(fill="x")
        bar = tk.Frame(row, bg=C["sidebar"], width=4)
        bar.pack(side="left", fill="y")
        label = tk.Label(row, text=f"  {icon}   {name}", anchor="w",
                         font=("Segoe UI", 11), bg=C["sidebar"], fg="white",
                         pady=11, cursor="hand2")
        label.pack(side="left", fill="x", expand=True)
        for widget in (row, label, bar):
            widget.bind("<Button-1>", lambda e, n=name: self.show(n))
            widget.bind("<Enter>", lambda e, w=(row, label): [
                x.configure(bg=C["sidebar_hover"]) for x in w])
            widget.bind("<Leave>", lambda e, n=name: self.paint_nav())
        return row, bar, label

    def paint_nav(self):
        for name, (row, bar, label) in self.nav.items():
            active = name == self.current
            colour = C["sidebar_hover"] if active else C["sidebar"]
            row.configure(bg=colour)
            label.configure(bg=colour, font=("Segoe UI", 11, "bold" if active
                                             else "normal"))
            bar.configure(bg=C["gold"] if active else colour)

    def show(self, name):
        self.current = name
        self.page_title.configure(text=name)
        self.pages[name].refresh()
        self.pages[name].tkraise()
        self.paint_nav()

    def refresh_all(self):
        for page in self.pages.values():
            page.refresh()
        self.demo_btn.configure(
            text="Clear sample data" if self.db.has_demo() else
            "Load sample data")

    def toast(self, text, kind="ok"):
        self.toast_label.configure(text=text, fg=C["ok"] if kind == "ok"
                                   else C["bad"])
        if self.toast_job:
            self.root.after_cancel(self.toast_job)
        self.toast_job = self.root.after(
            6000, lambda: self.toast_label.configure(text=""))

    def load_demo(self):
        if self.db.members():
            return self.toast("Sample data can only be loaded into an empty "
                              "gym.", "bad")
        self.db.seed_demo()
        self.refresh_all()
        self.toast("Sample data loaded (8 members, 5 months of bills).")

    def toggle_demo(self):
        if self.db.has_demo():
            if messagebox.askyesno("Clear sample data", "Remove all sample "
                                   "members and bills? Your own data stays."):
                self.db.clear_demo()
                self.refresh_all()
                self.toast("Sample data removed.")
        else:
            self.load_demo()

    def open_invoice(self, bill):
        try:
            path = invoice.save_invoice(bill)
        except OSError as error:
            return self.toast(f"Could not save the invoice: {error}", "bad")
        self.toast(f"Invoice saved: {pathlib.Path(path).name}")
        webbrowser.open(pathlib.Path(path).resolve().as_uri())

    def open_whatsapp(self, bill):
        url = invoice.whatsapp_url(bill)
        if not url:
            return self.toast("This member has no phone number saved.", "bad")
        webbrowser.open(url)
        self.toast("WhatsApp opened with the fee reminder.")


def main():
    root = tk.Tk()
    App(root)
    root.update_idletasks()
    width = min(1180, root.winfo_screenwidth() - 20)
    height = min(690, root.winfo_screenheight() - 90)
    root.geometry(f"{width}x{height}+{max((root.winfo_screenwidth() - width) // 2, 0)}+10")
    root.minsize(min(980, width), min(560, height))
    root.mainloop()


if __name__ == "__main__":
    main()
