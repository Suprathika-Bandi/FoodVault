"""
FoodVault Analytics & FEFO Engine
Calculates dashboard KPIs, FEFO recommendations, chart data distributions,
and food waste metrics directly from database records.
"""

from datetime import date, datetime
from collections import defaultdict
from typing import Dict, Any, List

from database import get_all_batches, get_all_products, get_disposal_records, get_all_storage_excursions
from shelf_life import (
    enrich_batch_shelf_life,
    STATUS_FRESH,
    STATUS_USE_SOON,
    STATUS_CRITICAL,
    STATUS_EXPIRED,
    parse_date
)


def get_dashboard_kpis(current_date: date = None) -> Dict[str, Any]:
    """
    Computes all 8 dashboard KPI metrics directly from real database records:
    1. Total Products
    2. Total Active Batches
    3. Fresh Batches
    4. Expiring Soon (Use Soon)
    5. Critical Batches
    6. Expired Batches
    7. Total Inventory Quantity
    8. Estimated Expired Stock
    """
    if current_date is None:
        current_date = date.today()

    products = get_all_products()
    raw_batches = get_all_batches()
    batches = [enrich_batch_shelf_life(b, current_date) for b in raw_batches]

    total_products = len(products)
    
    # Active batches are batches with quantity > 0
    active_batches = [b for b in batches if b.get("quantity", 0) > 0]
    total_active_batches = len(active_batches)

    fresh_count = sum(1 for b in active_batches if b["freshness_status"] == STATUS_FRESH)
    use_soon_count = sum(1 for b in active_batches if b["freshness_status"] == STATUS_USE_SOON)
    critical_count = sum(1 for b in active_batches if b["freshness_status"] == STATUS_CRITICAL)
    expired_count = sum(1 for b in active_batches if b["freshness_status"] == STATUS_EXPIRED)

    total_inventory_qty = sum(b.get("quantity", 0) for b in active_batches)
    estimated_expired_stock = sum(b.get("quantity", 0) for b in active_batches if b["freshness_status"] == STATUS_EXPIRED)
    at_risk_qty = sum(b.get("quantity", 0) for b in active_batches if b["freshness_status"] in (STATUS_USE_SOON, STATUS_CRITICAL))

    return {
        "total_products": total_products,
        "total_active_batches": total_active_batches,
        "fresh_batches": fresh_count,
        "expiring_soon_batches": use_soon_count,
        "critical_batches": critical_count,
        "expired_batches": expired_count,
        "total_inventory_qty": total_inventory_qty,
        "estimated_expired_stock": estimated_expired_stock,
        "at_risk_qty": at_risk_qty
    }


def get_chart_data(current_date: date = None) -> Dict[str, Any]:
    """
    Generates dynamic Chart.js datasets:
    - Product Category Distribution (Doughnut)
    - Freshness Status Distribution (Bar / Doughnut)
    - Monthly Expiry Timeline (Bar)
    """
    if current_date is None:
        current_date = date.today()

    raw_batches = get_all_batches()
    batches = [enrich_batch_shelf_life(b, current_date) for b in raw_batches if b.get("quantity", 0) > 0]

    # 1. Category Distribution
    category_qty = defaultdict(int)
    category_count = defaultdict(int)
    for b in batches:
        cat = b.get("category", "Other")
        category_qty[cat] += b.get("quantity", 0)
        category_count[cat] += 1

    category_labels = list(category_qty.keys()) if category_qty else ["No Batches"]
    category_values = [category_qty[c] for c in category_labels] if category_qty else [0]
    category_counts = [category_count[c] for c in category_labels] if category_qty else [0]

    # 2. Freshness Status Distribution
    status_counts = {
        STATUS_FRESH: 0,
        STATUS_USE_SOON: 0,
        STATUS_CRITICAL: 0,
        STATUS_EXPIRED: 0
    }
    status_quantities = {
        STATUS_FRESH: 0,
        STATUS_USE_SOON: 0,
        STATUS_CRITICAL: 0,
        STATUS_EXPIRED: 0
    }

    for b in batches:
        status = b["freshness_status"]
        if status in status_counts:
            status_counts[status] += 1
            status_quantities[status] += b.get("quantity", 0)

    # 3. Monthly Expiry Trends (Next 6 months + past)
    monthly_expiries = defaultdict(int)
    for b in batches:
        exp_date_str = b.get("expiry_date")
        if exp_date_str:
            try:
                dt = parse_date(exp_date_str)
                month_key = dt.strftime("%b %Y")
                monthly_expiries[month_key] += b.get("quantity", 0)
            except Exception:
                pass

    sorted_months = sorted(
        monthly_expiries.keys(),
        key=lambda m: datetime.strptime(m, "%b %Y")
    ) if monthly_expiries else ["No Data"]

    monthly_values = [monthly_expiries[m] for m in sorted_months] if monthly_expiries else [0]

    return {
        "categories": {
            "labels": category_labels,
            "quantities": category_values,
            "counts": category_counts
        },
        "freshness": {
            "labels": ["Fresh (>3d)", "Use Soon (2-3d)", "Critical (0-1d)", "Expired (<0d)"],
            "counts": [
                status_counts[STATUS_FRESH],
                status_counts[STATUS_USE_SOON],
                status_counts[STATUS_CRITICAL],
                status_counts[STATUS_EXPIRED]
            ],
            "quantities": [
                status_quantities[STATUS_FRESH],
                status_quantities[STATUS_USE_SOON],
                status_quantities[STATUS_CRITICAL],
                status_quantities[STATUS_EXPIRED]
            ],
            "colors": ["#20A464", "#F59E0B", "#EA580C", "#DC2626"]
        },
        "monthly_trends": {
            "labels": sorted_months,
            "values": monthly_values
        }
    }


def get_fefo_recommendations(current_date: date = None) -> List[Dict[str, Any]]:
    """
    FEFO (First Expiry, First Out) logic:
    - Groups batches by product
    - Active batches (quantity > 0)
    - Excludes expired batches from standard selling recommendations
    - Sorts active batches by earliest expiry date first
    - Assigns Priority order (Priority 1: Immediate Dispatch, Priority 2: Next in Queue, etc.)
    """
    if current_date is None:
        current_date = date.today()

    raw_batches = get_all_batches()
    batches = [enrich_batch_shelf_life(b, current_date) for b in raw_batches]

    # Exclude expired batches and zero quantity batches from standard FEFO dispatch
    fefo_candidates = [
        b for b in batches 
        if b.get("quantity", 0) > 0 and b["freshness_status"] != STATUS_EXPIRED
    ]

    # Group by product_id
    grouped_products = defaultdict(list)
    for b in fefo_candidates:
        grouped_products[b["product_id"]].append(b)

    fefo_results = []

    for product_id, product_batches in grouped_products.items():
        # Sort by expiry_date ASC (earliest expiry first)
        sorted_batches = sorted(product_batches, key=lambda x: (x["expiry_date"], x["id"]))

        first_batch = sorted_batches[0]
        product_info = {
            "product_id": product_id,
            "product_name": first_batch["product_name"],
            "category": first_batch["category"],
            "storage_type": first_batch["storage_type"],
            "total_available_qty": sum(b["quantity"] for b in sorted_batches),
            "batches": []
        }

        for idx, b in enumerate(sorted_batches):
            priority_num = idx + 1
            if priority_num == 1:
                priority_label = "Priority 1 (Dispatch First)"
                priority_badge = "bg-danger" if b["freshness_status"] == STATUS_CRITICAL else "bg-warning text-dark"
                action_advice = "Fastest-expiring batch: Pick and sell before all others."
            elif priority_num == 2:
                priority_label = "Priority 2 (Next in Queue)"
                priority_badge = "bg-info text-dark"
                action_advice = "Hold in reserve. Move to front as soon as Priority 1 depletes."
            else:
                priority_label = f"Priority {priority_num} (Reserve)"
                priority_badge = "bg-secondary"
                action_advice = "Fresh backup stock. Rotate behind earlier-expiring batches."

            b_copy = dict(b)
            b_copy["fefo_priority"] = priority_num
            b_copy["fefo_label"] = priority_label
            b_copy["fefo_badge"] = priority_badge
            b_copy["fefo_advice"] = action_advice
            product_info["batches"].append(b_copy)

        fefo_results.append(product_info)

    # Sort products alphabetically by name
    fefo_results.sort(key=lambda p: p["product_name"])
    return fefo_results


def get_expiry_alerts(current_date: date = None) -> Dict[str, Any]:
    """
    Generates operational alerts categorized into:
    - Expired Batches (Require immediate removal)
    - Critical Batches (0-1 days remaining)
    - Use Soon Batches (2-3 days remaining)
    - Approaching Expiry Batches (4-7 days remaining)
    - Storage Excursions (Batches with recorded temperature anomalies)
    """
    if current_date is None:
        current_date = date.today()

    raw_batches = get_all_batches()
    batches = [enrich_batch_shelf_life(b, current_date) for b in raw_batches if b.get("quantity", 0) > 0]

    expired_alerts = [b for b in batches if b["freshness_status"] == STATUS_EXPIRED]
    critical_alerts = [b for b in batches if b["freshness_status"] == STATUS_CRITICAL]
    use_soon_alerts = [b for b in batches if b["freshness_status"] == STATUS_USE_SOON]
    approaching_alerts = [b for b in batches if 4 <= b["remaining_days"] <= 7]

    storage_excursions = get_all_storage_excursions()

    total_alert_count = len(expired_alerts) + len(critical_alerts) + len(use_soon_alerts) + len(storage_excursions)

    return {
        "total_alert_count": total_alert_count,
        "expired": expired_alerts,
        "critical": critical_alerts,
        "use_soon": use_soon_alerts,
        "approaching": approaching_alerts,
        "storage_excursions": storage_excursions
    }


def get_food_waste_analytics(current_date: date = None) -> Dict[str, Any]:
    """
    Food Waste Analytics:
    - Total expired quantity
    - Number of expired batches
    - Category-wise expired stock
    - Potentially at-risk inventory quantity (USE SOON + CRITICAL)
    - Waste percentage calculation
    - Disposal records summary
    """
    if current_date is None:
        current_date = date.today()

    raw_batches = get_all_batches()
    batches = [enrich_batch_shelf_life(b, current_date) for b in raw_batches]
    disposals = get_disposal_records()

    active_batches = [b for b in batches if b.get("quantity", 0) > 0]
    total_inventory = sum(b.get("quantity", 0) for b in active_batches)

    expired_batches = [b for b in active_batches if b["freshness_status"] == STATUS_EXPIRED]
    total_expired_qty = sum(b.get("quantity", 0) for b in expired_batches)
    total_expired_batch_count = len(expired_batches)

    # Category-wise breakdown of expired stock
    category_expired_qty = defaultdict(int)
    for b in expired_batches:
        category_expired_qty[b.get("category", "Other")] += b.get("quantity", 0)

    # At-risk stock (0 to 3 days left)
    at_risk_batches = [b for b in active_batches if b["freshness_status"] in (STATUS_USE_SOON, STATUS_CRITICAL)]
    total_at_risk_qty = sum(b.get("quantity", 0) for b in at_risk_batches)

    # Confirmed logged disposals
    total_disposed_qty = sum(d.get("quantity_disposed", 0) for d in disposals)
    total_disposal_events = len(disposals)

    # Waste percentage (expired active quantity vs total active inventory)
    waste_percentage = 0.0
    if total_inventory > 0:
        waste_percentage = round((total_expired_qty / total_inventory) * 100, 1)

    # At-risk percentage
    at_risk_percentage = 0.0
    if total_inventory > 0:
        at_risk_percentage = round((total_at_risk_qty / total_inventory) * 100, 1)

    return {
        "total_inventory": total_inventory,
        "total_expired_qty": total_expired_qty,
        "total_expired_batch_count": total_expired_batch_count,
        "category_expired": dict(category_expired_qty),
        "total_at_risk_qty": total_at_risk_qty,
        "waste_percentage": waste_percentage,
        "at_risk_percentage": at_risk_percentage,
        "total_disposed_qty": total_disposed_qty,
        "total_disposal_events": total_disposal_events,
        "disposal_records": disposals,
        "expired_batches": expired_batches,
        "at_risk_batches": at_risk_batches
    }
