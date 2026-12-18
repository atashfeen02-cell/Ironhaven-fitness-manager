"""
Business rules: validation, fee calculation, body metrics, formatting.
Pure functions only (no GUI, no database), so they are easy to test.
"""

import math
import re
from datetime import date, datetime

import config


# ---------------------------------------------------------------- helpers
def is_number(value):
    """True for a real, finite number (booleans are rejected)."""
    return (isinstance(value, (int, float)) and not isinstance(value, bool)
            and math.isfinite(value))


def money(value):
    """Format rupees, e.g. 12500 -> 'Rs 12,500'."""
    return f"{config.CURRENCY} {round(value):,}"


def compact_money(value):
    """Short form for chart labels: 45000 -> '45k'."""
    if abs(value) >= 1_000_000:
        return f"{value / 1_000_000:.1f}M"
    if abs(value) >= 1000:
        return f"{value / 1000:.0f}k"
    return f"{value:.0f}"


def month_key(day=None):
    """'YYYY-MM' for a date (default today)."""
    return (day or date.today()).strftime("%Y-%m")


def shift_month(month, offset):
    """Move a 'YYYY-MM' key forward or backward by whole months."""
    year, number = int(month[:4]), int(month[5:7])
    index = year * 12 + (number - 1) + offset
    return f"{index // 12:04d}-{index % 12 + 1:02d}"


def month_name(month):
    """'2026-12' -> 'December 2026'."""
    return datetime.strptime(month, "%Y-%m").strftime("%B %Y")


def short_month(month):
    """'2026-12' -> 'Dec'."""
    return datetime.strptime(month, "%Y-%m").strftime("%b")


def due_date(month):
    """Fees are due on config.DUE_DAY of the billing month."""
    return date(int(month[:4]), int(month[5:7]), config.DUE_DAY)


def bill_status(bill, today=None):
    """Return 'Paid', 'Pending' or 'Overdue' for a bill record."""
    if bill.get("status") == "Paid":
        return "Paid"
    return "Overdue" if (today or date.today()) > due_date(bill["month"]) \
        else "Pending"


# ------------------------------------------------------------- validation
NAME_PATTERN = re.compile(r"[^\W\d_]+(?:[ .'\-][^\W\d_]+)*\.?")


def validate_name(name):
    """Return a cleaned name or raise ValueError."""
    name = " ".join(str(name).split())
    if not name:
        raise ValueError("Enter the member's name.")
    if len(name) > 60 or not NAME_PATTERN.fullmatch(name):
        raise ValueError("Name may contain letters, spaces, . ' - only.")
    return name


def validate_phone(phone):
    """Accept 03XX-XXXXXXX or +923XXXXXXXXX. Return '03XX-XXXXXXX' or ''."""
    cleaned = re.sub(r"[\s\-]", "", str(phone or ""))
    if not cleaned:
        return ""
    if cleaned.startswith("+92"):
        cleaned = "0" + cleaned[3:]
    elif cleaned.startswith("92") and len(cleaned) == 12:
        cleaned = "0" + cleaned[2:]
    if not re.fullmatch(r"03\d{9}", cleaned):
        raise ValueError("Phone must look like 0300-1234567.")
    return f"{cleaned[:4]}-{cleaned[4:]}"


def phone_international(phone):
    """'0300-1234567' -> '923001234567' (for WhatsApp links), or ''."""
    digits = re.sub(r"\D", "", phone or "")
    return "92" + digits[1:] if len(digits) == 11 and digits[0] == "0" else ""


def _number(value, label):
    try:
        number = float(str(value).strip())
    except ValueError:
        raise ValueError(f"{label} must be a number.") from None
    if not math.isfinite(number):
        raise ValueError(f"{label} must be a number.")
    return number


def validate_weight(value):
    """Body weight in kg (20-300)."""
    weight = _number(value, "Weight")
    if not 20 <= weight <= 300:
        raise ValueError("Weight must be between 20 and 300 kg.")
    return weight


def validate_target(value):
    """Target weight in kg. Blank means 'no target' (0)."""
    if not str(value or "").strip():
        return 0.0
    target = _number(value, "Target weight")
    if not 20 <= target <= 300:
        raise ValueError("Target weight must be between 20 and 300 kg.")
    return target


def validate_height(value):
    """Height in cm (120-230). Blank means 'unknown' (0)."""
    if not str(value or "").strip():
        return 0.0
    height = _number(value, "Height")
    if not 120 <= height <= 230:
        raise ValueError("Height must be between 120 and 230 cm.")
    return height


def validate_plan(plan):
    if plan not in config.MONTHLY_FEES:
        raise ValueError("Choose a membership plan.")
    return plan


def validate_goal(goal):
    if goal not in config.GOALS:
        raise ValueError("Choose a fitness goal.")
    return goal


def _whole(value, label):
    text = str(value).strip()
    try:
        number = int(text)
        if str(number) != text.lstrip("+"):
            raise ValueError
    except ValueError:
        raise ValueError(f"{label} must be a whole number.") from None
    if number < 0:
        raise ValueError(f"{label} cannot be negative.")
    return number


def validate_sessions(value):
    """Personal training sessions per week (0-5)."""
    sessions = _whole(value, "Training sessions")
    if sessions > config.MAX_PT_SESSIONS:
        raise ValueError(f"Training is 0 to {config.MAX_PT_SESSIONS} "
                         "sessions a week.")
    return sessions


def validate_classes(value, plan):
    """Group class passes per month (Standard and Premium only)."""
    classes = _whole(value, "Class passes")
    if classes > config.MAX_CLASS_PASSES:
        raise ValueError(f"Maximum {config.MAX_CLASS_PASSES} class passes "
                         "a month.")
    if classes and plan not in config.CLASS_PLANS:
        raise ValueError("The Basic plan does not include group classes.")
    return classes


# ----------------------------------------------------------------- costs
def calculate_costs(plan, sessions, classes, discount_name="No discount"):
    """Return the itemised monthly cost (whole rupees)."""
    validate_plan(plan)
    sessions = validate_sessions(sessions)
    classes = validate_classes(classes, plan)
    if discount_name not in config.DISCOUNTS:
        raise ValueError("Unknown discount.")

    membership = config.MONTHLY_FEES[plan]
    training = sessions * config.PT_RATE_PER_SESSION * config.WEEKS_PER_MONTH
    class_fee = classes * config.CLASS_PASS_FEE
    discount = round(membership * config.DISCOUNTS[discount_name])
    return {
        "membership_fee": membership, "pt_fee": training,
        "class_fee": class_fee, "discount": discount,
        "total": membership + training + class_fee - discount,
    }


# --------------------------------------------------------- body metrics
def bmi(weight, height_cm):
    """Body Mass Index, or None if the height is unknown."""
    if not height_cm:
        return None
    return weight / (height_cm / 100) ** 2


def bmi_band(value):
    """WHO adult BMI band."""
    if value < 18.5:
        return "Underweight"
    if value < 25:
        return "Normal"
    if value < 30:
        return "Overweight"
    return "Obese"


def goal_progress(weight, goal, target):
    """Return (ok, message) describing progress toward the goal weight."""
    if target <= 0:
        return True, "No target weight set"
    if goal == "Fat loss":
        if weight <= target:
            return True, f"Target reached ({target:g} kg)"
        return True, f"{weight - target:.1f} kg to lose to reach {target:g} kg"
    if goal == "Muscle gain":
        if weight >= target:
            return True, f"Target reached ({target:g} kg)"
        return True, f"{target - weight:.1f} kg to gain to reach {target:g} kg"
    gap = abs(weight - target)
    if gap <= 2:
        return True, f"Within {gap:.1f} kg of the {target:g} kg target"
    side = "above" if weight > target else "below"
    return False, f"{gap:.1f} kg {side} the {target:g} kg target"
