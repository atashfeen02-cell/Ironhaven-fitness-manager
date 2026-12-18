## Copyright & Usage Notice

© 2026 Tashfeen Ali. All Rights Reserved.

IronHaven Fitness is an original software project developed by Tashfeen Ali.

This repository is publicly available for portfolio viewing and professional evaluation purposes only.

No permission is granted to copy, modify, redistribute, reproduce, or commercially use this software or any part of its source code without prior written permission from the copyright owner.

Viewing the source code for recruitment, educational evaluation, and review purposes is permitted.

For permission or enquiries, please contact the repository owner through GitHub.

# IronHaven Fitness Manager

A desktop app for running a gym in Pakistan: monthly memberships in **PKR**, personal training and class-pass billing, member **goal tracking (BMI and weight trend)**, payment tracking (**Cash / Easypaisa / JazzCash / Bank transfer**), **WhatsApp fee reminders**, printable invoices and a live dashboard with forecasts. Built with Python, Tkinter and SQLite, with **no third-party packages**.


## Screenshots

| Dashboard | Live billing |
|---|---|
| ![Dashboard](docs/screenshots/dashboard.png) | ![Billing](docs/screenshots/billing.png) |

| Members | Payments |
|---|---|
| ![Members](docs/screenshots/members.png) | ![Payments](docs/screenshots/payments.png) |

*Screenshots use the built-in sample data.*

## Features

- **Dashboard:** billed vs collected, outstanding amount, overdue count, revenue chart, collection donut, smart alerts (charts drawn on a Tkinter Canvas)
- **Live billing calculator:** results update as you type; membership plans, personal training, class passes and discounts (Student, Couple / Family, Referral) with rules enforced (e.g. Basic has no group classes)
- **Goal tracking:** each member has a goal (Fat loss, Muscle gain, Maintain weight), target weight and height. The app shows BMI, progress to target, and whether the weight trend fits the goal ("Losing ~1.3 kg/month, target in ~4 months" or "progress has stalled")
- **Payments:** Pending / Overdue / Paid status (fees due on the 5th), record the payment method, filter by status or month
- **WhatsApp reminders:** one click opens WhatsApp with a ready-made fee reminder
- **Invoices:** printable HTML invoice with a PAID / PENDING / OVERDUE stamp (print to PDF from the browser)
- **Forecast:** next-month revenue estimate with a confidence level
- **Members:** add / edit / delete, search, Pakistani phone validation (`03XX-XXXXXXX`)
- **CSV export** (protected against spreadsheet formula injection)
- **SQLite database** stored in `%APPDATA%\IronHavenFitness`, one-click sample data for demos

> The forecast is classical statistics (a weighted moving average blended with a least-squares trend), not machine learning. BMI is a rough guide, not medical advice.

## Pricing (editable in `config.py`)

| Item | Price |
|---|---|
| Basic membership | Rs 6,000 / month (gym floor) |
| Standard membership | Rs 9,000 / month (+ group classes) |
| Premium membership | Rs 13,000 / month (+ group classes) |
| Personal training | Rs 1,200 per session, max 5 sessions per week |
| Group class pass | Rs 600 per class (Standard and Premium only) |
| Discounts | Student 10%, Couple / Family 15%, Referral 5% (on membership) |

Example: Premium, 3 sessions a week and 8 class passes = 13,000 + 14,400 + 4,800 = **Rs 32,200**.

## Run it

Requires Python 3.8+ (Tkinter is included with the standard Windows installer).

```bash
python app.py
```

Click **Load sample data** in the sidebar to explore.

## Build the Windows .exe

On Windows, double-click `build_exe.bat`. The app appears in `dist\IronHavenFitness.exe`.

Or use GitHub: push the repo, open the **Actions** tab, run **Build Windows EXE**, and download the artifact.

## Tests

```bash
python -m unittest tests -v
```

22 tests cover pricing rules, validation, BMI and goal logic, database operations, forecasting, alerts, invoices, WhatsApp links and CSV safety. Tests use a temporary database.

## Project structure

```
app.py         GUI: sidebar, Dashboard, Billing, Members, Payments
core.py        Business rules and validation (pure functions)
storage.py     SQLite database layer
insights.py    Forecasting, goal tracking, gym summary
invoice.py     HTML invoices, WhatsApp reminders, CSV export
charts.py      Canvas charts (bars, line, donut)
config.py      Gym name, prices, discounts, colours
tests.py       Automated tests
```

## Design notes

- Business rules live in `core.py` and are enforced again in the database layer, so the GUI can never save an invalid bill.
- A paid bill cannot be overwritten; deleting a member cascades to their bills.
- All invoice text is HTML-escaped.

## Roadmap

Attendance check-ins, PDF invoices, SMS reminders, workout plans, a web version.

## Author

**Tashfeen Ali**, Karachi.
