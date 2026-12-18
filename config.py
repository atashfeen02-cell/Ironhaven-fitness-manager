"""
IronHaven Fitness Manager - settings.

Change the values in this file to adapt the app to another gym:
name, membership fees (PKR), add-ons, discounts, payment methods, colours.
"""

import os

APP_NAME = "IronHaven Fitness Manager"
APP_VERSION = "2.0"
CLUB_NAME = "IRONHAVEN FITNESS CLUB"
CLUB_LINES = ("IRONHAVEN", "FITNESS CLUB")
CLUB_CITY = "Karachi, Pakistan"

CURRENCY = "Rs"
WEEKS_PER_MONTH = 4
MONTHLY_FEES = {"Basic": 6000, "Standard": 9000, "Premium": 13000}
PT_RATE_PER_SESSION = 1200       # personal training, per session
MAX_PT_SESSIONS = 5              # per week
CLASS_PASS_FEE = 600             # per group class (Zumba, spin, HIIT ...)
CLASS_PLANS = ("Standard", "Premium")   # Basic = gym floor only
MAX_CLASS_PASSES = 20            # per month

# Discounts apply to the membership fee only
DISCOUNTS = {
    "No discount": 0.0,
    "Student (10%)": 0.10,
    "Couple / Family (15%)": 0.15,
    "Referral (5%)": 0.05,
}
GOALS = ("Fat loss", "Muscle gain", "Maintain weight")
PAYMENT_METHODS = ("Cash", "Easypaisa", "JazzCash", "Bank transfer")
DUE_DAY = 5   # fees are due on the 5th of the month
GYM_NOTE = "Please show your membership card at the front desk."

COLORS = {
    "bg": "#f4f5f7", "card": "#ffffff", "sidebar": "#14181f",
    "sidebar_hover": "#222833", "accent": "#ff6a13", "accent_dark": "#d9560a",
    "gold": "#f5a524", "text": "#171b22", "muted": "#6b7482",
    "line": "#e4e7ec", "ok": "#1e9e63", "warn": "#c77700", "bad": "#d1352b",
    "soft": "#f1f4f8",
}


def data_folder():
    """Folder for the database and invoices (created on first use)."""
    base = os.environ.get("APPDATA") or os.path.join(
        os.path.expanduser("~"), ".local", "share")
    folder = os.path.join(base, "IronHavenFitness")
    os.makedirs(folder, exist_ok=True)
    return folder
