"""
Smart insights: cost forecasting, goal-progress tracking, gym summary.

Classical statistics (weighted moving average + least-squares trend), not
machine learning. Wording uses "could" and "forecast" because the results
are estimates from past data.
"""

import statistics
from datetime import date

import config
import core

STABLE_KG_PER_MONTH = 0.25   # below this the weight is "flat"
MAINTAIN_DRIFT = 0.5         # kg/month drift allowed when maintaining
ANOMALY_PERCENT = 0.25
PT_SHARE_TIP = 0.40


def linear_fit(values):
    """Least-squares line through values. Return (slope, intercept)."""
    count = len(values)
    if count == 0:
        return 0.0, 0.0
    if count == 1:
        return 0.0, float(values[0])
    mean_x = (count - 1) / 2
    mean_y = sum(values) / count
    spread = sum((x - mean_x) ** 2 for x in range(count))
    slope = sum((x - mean_x) * (y - mean_y)
                for x, y in enumerate(values)) / spread
    return slope, mean_y - slope * mean_x


def forecast_next_cost(totals):
    """Forecast next month's bill from past monthly totals (oldest first).
    Returns None or {'forecast', 'confidence', 'months_used'}."""
    count = len(totals)
    if count == 0:
        return None
    recent = totals[-3:]
    weights = range(1, len(recent) + 1)
    moving = sum(w * v for w, v in zip(weights, recent)) / sum(weights)
    if count >= 3:
        slope, intercept = linear_fit(totals)
        forecast = 0.5 * moving + 0.5 * (slope * count + intercept)
    else:
        forecast = moving
    mean = sum(totals) / count
    variation = statistics.pstdev(totals) / mean if mean > 0 else 0
    if count >= 4 and variation < 0.10:
        confidence = "High"
    elif count >= 3 and variation < 0.25:
        confidence = "Medium"
    else:
        confidence = "Low"
    return {"forecast": max(forecast, 0.0), "confidence": confidence,
            "months_used": count}


def goal_trend_insight(weight, goal, target, slope, months):
    """Return (level, text) on whether the weight trend fits the goal."""
    rate = abs(slope)
    if goal == "Maintain weight":
        if rate <= MAINTAIN_DRIFT:
            return "ok", f"Weight is steady ({slope:+.2f} kg/month)."
        return "warn", (f"Weight is drifting {slope:+.2f} kg/month; review "
                        "diet and training.")

    losing = goal == "Fat loss"
    reached = target > 0 and (weight <= target if losing else weight >= target)
    if reached:
        return "ok", "Goal reached! Time to set a new target."

    toward = slope <= -STABLE_KG_PER_MONTH if losing \
        else slope >= STABLE_KG_PER_MONTH
    if toward:
        text = f"{'Losing' if losing else 'Gaining'} ~{rate:.2f} kg/month."
        if target > 0:
            text += f" Target in ~{abs(weight - target) / rate:.1f} months."
        return "ok", text
    if rate < STABLE_KG_PER_MONTH:
        return "warn", "Weight is flat: progress has stalled."
    return "warn", (f"Weight is moving away from the {goal.lower()} goal "
                    f"({slope:+.2f} kg/month).")


def build_insights(member, series):
    """Insights for one member. member = dict with weight, goal,
    target_weight, height_cm. series = list of dicts with month, weight,
    total, pt_fee (oldest first, including the bill being previewed)."""
    out = []
    weight = member["weight"]
    value = core.bmi(weight, member.get("height_cm", 0))
    if value:
        out.append(("info", f"BMI {value:.1f} ({core.bmi_band(value)}). "
                            "A rough guide only."))

    if len(series) >= 2:
        slope, _ = linear_fit([r["weight"] for r in series])
        out.append(goal_trend_insight(weight, member["goal"],
                                      member.get("target_weight", 0), slope,
                                      len(series)))
    else:
        out.append(("info", "Add another month to see the weight trend."))

    totals = [r["total"] for r in series]
    result = forecast_next_cost(totals)
    if result:
        note = ("early estimate" if result["months_used"] < 3
                else f"{result['confidence']} confidence")
        out.append(("info", f"Forecast next month: "
                            f"{core.money(result['forecast'])} ({note}, "
                            f"{result['months_used']} month(s) of history)."))

    if len(totals) >= 3:
        usual = sum(totals[:-1]) / (len(totals) - 1)
        if usual > 0:
            change = (totals[-1] - usual) / usual
            if abs(change) >= ANOMALY_PERCENT:
                word = "above" if change > 0 else "below"
                out.append(("warn", f"This bill is {abs(change) * 100:.0f}% "
                                    f"{word} the usual {core.money(usual)}."))

    if series and series[-1]["total"] > 0:
        share = series[-1]["pt_fee"] / series[-1]["total"]
        if share >= PT_SHARE_TIP:
            step = config.PT_RATE_PER_SESSION * config.WEEKS_PER_MONTH
            out.append(("info", f"Personal training is {share * 100:.0f}% of "
                                f"the bill; each weekly session adds "
                                f"{core.money(step)} a month."))
    return out


def member_series(bills, member_id):
    """One bill per month for a member, oldest first."""
    rows = [b for b in bills if b["member_id"] == member_id]
    return sorted(rows, key=lambda b: b["month"])


def series_view(rows):
    return [{"month": b["month"], "weight": b["weight"], "total": b["total"],
             "pt_fee": b["pt_fee"]} for b in rows]


def club_summary(members, bills, today=None):
    """KPI numbers and alerts for the dashboard."""
    today = today or date.today()
    current = core.month_key(today)
    this_month = [b for b in bills if b["month"] == current]
    billed = sum(b["total"] for b in this_month)
    collected = sum(b["total"] for b in this_month if b["status"] == "Paid")

    unpaid = [b for b in bills if b["status"] != "Paid"]
    overdue = [b for b in unpaid if core.bill_status(b, today) == "Overdue"]
    outstanding = sum(b["total"] for b in unpaid)

    monthly = {}
    for b in bills:
        entry = monthly.setdefault(b["month"], [0, 0])
        entry[0] += b["total"]
        entry[1] += b["total"] if b["status"] == "Paid" else 0
    months = sorted(monthly)[-6:]

    forecast_total, alerts, reached = 0.0, [], []
    for member in members:
        series = series_view(member_series(bills, member["id"]))
        result = forecast_next_cost([r["total"] for r in series])
        if result:
            forecast_total += result["forecast"]
        if len(series) >= 2:
            slope, _ = linear_fit([r["weight"] for r in series])
            level, text = goal_trend_insight(
                member["weight"], member["goal"], member["target_weight"],
                slope, len(series))
            if level == "warn":
                alerts.append(("warn", f"{member['name']}: {text}"))
            elif text.startswith("Goal reached"):
                reached.append(member["name"])

    if overdue:
        amount = sum(b["total"] for b in overdue)
        alerts.insert(0, ("bad", f"{len(overdue)} overdue payment(s), "
                                 f"{core.money(amount)} to collect."))
    if reached:
        alerts.append(("ok", f"Goal reached: {', '.join(reached)}. "
                             "A great moment to celebrate and re-plan!"))

    return {
        "month": current, "billed": billed, "collected": collected,
        "outstanding": outstanding, "overdue_count": len(overdue),
        "collection_rate": (collected / billed * 100) if billed else 0.0,
        "member_count": len(members), "forecast_next": forecast_total,
        "monthly": [(m, monthly[m][0], monthly[m][1]) for m in months],
        "paid_amount": collected, "pending_amount": billed - collected,
        "alerts": alerts,
    }
