"""
FoodVault Shelf-Life Analytics Engine
Centralized calculations for remaining shelf life and freshness status classifications.

Operational inventory alert rules:
- FRESH: More than 3 days remaining (> 3 days)
- USE SOON: 2-3 days remaining (2 to 3 days)
- CRITICAL: 0-1 days remaining (0 to 1 days, today is 0 days -> CRITICAL)
- EXPIRED: Expiry date has passed (< 0 days)

Note: These classifications are operational inventory alerts for retail/storage
decision making, not laboratory-validated scientific freshness or safety tests.
"""

from datetime import date, datetime
from typing import Dict, Any, Union


# Operational Status Constants
STATUS_FRESH = "FRESH"
STATUS_USE_SOON = "USE SOON"
STATUS_CRITICAL = "CRITICAL"
STATUS_EXPIRED = "EXPIRED"

# Status metadata for consistent UI badges and color coding
STATUS_CONFIG = {
    STATUS_FRESH: {
        "label": "Fresh",
        "badge_class": "badge-fresh",
        "color": "#20A464",
        "bg_color": "#E8F8F0",
        "icon": "bi-check-circle-fill",
        "recommendation": "Standard storage. Keep in regular rotation."
    },
    STATUS_USE_SOON: {
        "label": "Use Soon",
        "badge_class": "badge-use-soon",
        "color": "#F59E0B",
        "bg_color": "#FEF3C7",
        "icon": "bi-clock-history",
        "recommendation": "Prioritize selling or processing. Move ahead in FEFO queue."
    },
    STATUS_CRITICAL: {
        "label": "Critical",
        "badge_class": "badge-critical",
        "color": "#EA580C",
        "bg_color": "#FFEDD5",
        "icon": "bi-exclamation-triangle-fill",
        "recommendation": "Immediate action required. Apply promotional discount or prioritize dispatch."
    },
    STATUS_EXPIRED: {
        "label": "Expired",
        "badge_class": "badge-expired",
        "color": "#DC2626",
        "bg_color": "#FEE2E2",
        "icon": "bi-x-octagon-fill",
        "recommendation": "Remove expired stock from customer sale immediately. Log disposal or donation."
    }
}


def parse_date(date_val: Union[str, date, datetime]) -> date:
    """Parses date string (YYYY-MM-DD) or date/datetime object into a datetime.date."""
    if isinstance(date_val, datetime):
        return date_val.date()
    if isinstance(date_val, date):
        return date_val
    if isinstance(date_val, str):
        # Handle standard ISO YYYY-MM-DD
        return datetime.strptime(date_val[:10], "%Y-%m-%d").date()
    raise ValueError(f"Unsupported date format: {date_val}")


def calculate_remaining_days(expiry_date: Union[str, date, datetime], current_date: date = None) -> int:
    """
    Calculates Remaining Shelf Life = Expiry Date - Current Date.
    Returns negative values if expired, 0 if expires today, positive if future.
    """
    if current_date is None:
        current_date = date.today()
    exp_d = parse_date(expiry_date)
    curr_d = parse_date(current_date)
    return (exp_d - curr_d).days


def classify_freshness(remaining_days: int) -> str:
    """
    Classifies inventory operational status based on remaining days:
    - > 3 days: FRESH
    - 2-3 days: USE SOON
    - 0-1 days: CRITICAL (0 = today is CRITICAL)
    - < 0 days: EXPIRED
    """
    if remaining_days > 3:
        return STATUS_FRESH
    elif remaining_days >= 2:
        return STATUS_USE_SOON
    elif remaining_days >= 0:
        return STATUS_CRITICAL
    else:
        return STATUS_EXPIRED


def format_remaining_days_display(remaining_days: int) -> str:
    """
    Returns user-friendly display string for shelf life without hiding negative signs.
    """
    if remaining_days > 1:
        return f"{remaining_days} days left"
    elif remaining_days == 1:
        return "1 day left (Tomorrow)"
    elif remaining_days == 0:
        return "Expires today (0 days)"
    elif remaining_days == -1:
        return "Expired 1 day ago"
    else:
        return f"Expired {abs(remaining_days)} days ago"


def enrich_batch_shelf_life(batch: Dict[str, Any], current_date: date = None) -> Dict[str, Any]:
    """
    Takes a batch dictionary or sqlite3.Row dict, computes shelf-life metrics,
    and returns an enriched dictionary with status, remaining days, and styling config.
    """
    if current_date is None:
        current_date = date.today()

    batch_dict = dict(batch)
    expiry_date = batch_dict.get("expiry_date")
    
    if not expiry_date:
        batch_dict["remaining_days"] = 0
        batch_dict["freshness_status"] = STATUS_CRITICAL
        batch_dict["shelf_life_display"] = "No expiry date"
        batch_dict["status_info"] = STATUS_CONFIG[STATUS_CRITICAL]
        return batch_dict

    remaining_days = calculate_remaining_days(expiry_date, current_date)
    status = classify_freshness(remaining_days)
    config = STATUS_CONFIG.get(status, STATUS_CONFIG[STATUS_CRITICAL])

    batch_dict["remaining_days"] = remaining_days
    batch_dict["freshness_status"] = status
    batch_dict["shelf_life_display"] = format_remaining_days_display(remaining_days)
    batch_dict["status_info"] = config
    
    # Calculate percentage of shelf-life elapsed if packaging_date is present
    pkg_date = batch_dict.get("packaging_date")
    if pkg_date:
        try:
            p_date = parse_date(pkg_date)
            e_date = parse_date(expiry_date)
            total_shelf_days = (e_date - p_date).days
            if total_shelf_days > 0:
                elapsed_days = (current_date - p_date).days
                elapsed_pct = min(100, max(0, round((elapsed_days / total_shelf_days) * 100)))
                batch_dict["shelf_life_elapsed_pct"] = elapsed_pct
                batch_dict["total_shelf_days"] = total_shelf_days
            else:
                batch_dict["shelf_life_elapsed_pct"] = 100
                batch_dict["total_shelf_days"] = 0
        except Exception:
            batch_dict["shelf_life_elapsed_pct"] = None
    else:
        batch_dict["shelf_life_elapsed_pct"] = None

    return batch_dict
