from collections import defaultdict
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List

from app.database import get_database
from app.models.collections import (
    CUSTOMERS_COLLECTION,
    ORDERS_COLLECTION,
    PRODUCTS_COLLECTION,
    serialize_doc,
)


def _as_utc(dt: Any) -> datetime:
    if isinstance(dt, datetime):
        return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)
    return datetime.now(timezone.utc)


async def get_dashboard_analytics() -> Dict[str, Any]:
    """Compute real analytics from MongoDB.

    IMPORTANT: Revenue is calculated strictly from verified paid orders
    (payment_status == 'paid' and order_status != 'cancelled'),
    clearly distinguishing delivered orders, pending payments, and cancelled orders.
    """
    db = get_database()
    now = datetime.now(timezone.utc)

    orders = await db[ORDERS_COLLECTION].find({}).to_list(length=10000)
    products = await db[PRODUCTS_COLLECTION].find({}).to_list(length=5000)
    total_customers = await db[CUSTOMERS_COLLECTION].count_documents({})

    total_orders = len(orders)
    pending_orders = 0
    delivered_orders = 0
    cancelled_orders = 0

    verified_revenue = 0.0
    delivered_revenue = 0.0
    pending_payment_amount = 0.0
    cancelled_order_amount = 0.0

    status_counts: Dict[str, int] = {
        "pending": 0,
        "confirmed": 0,
        "processing": 0,
        "shipped": 0,
        "delivered": 0,
        "cancelled": 0,
    }
    payment_status_counts: Dict[str, int] = {
        "paid": 0,
        "pending": 0,
        "failed": 0,
        "refunded": 0,
    }

    # Buckets for charts
    daily_map: Dict[str, Dict[str, float]] = {}
    for i in range(13, -1, -1):
        d = (now - timedelta(days=i)).strftime("%Y-%m-%d")
        daily_map[d] = {"revenue": 0.0, "orders": 0}

    weekly_map: Dict[str, Dict[str, float]] = {}
    for i in range(7, -1, -1):
        week_start = (now - timedelta(weeks=i))
        iso = week_start.isocalendar()
        wk_key = f"{iso.year}-W{iso.week:02d}"
        weekly_map[wk_key] = {"revenue": 0.0, "orders": 0}

    monthly_map: Dict[str, Dict[str, float]] = {}
    for i in range(5, -1, -1):
        year = now.year
        month = now.month - i
        while month <= 0:
            month += 12
            year -= 1
        m_key = f"{year}-{month:02d}"
        monthly_map[m_key] = {"revenue": 0.0, "orders": 0}

    product_sales: Dict[str, Dict[str, Any]] = defaultdict(
        lambda: {"product_name": "", "units_sold": 0, "revenue": 0.0}
    )

    for order in orders:
        o_status = order.get("order_status", "pending")
        p_status = order.get("payment_status", "pending")
        total = float(order.get("final_total", 0.0))
        created_at = _as_utc(order.get("created_at"))

        if o_status in status_counts:
            status_counts[o_status] += 1
        if p_status in payment_status_counts:
            payment_status_counts[p_status] += 1

        if o_status in ("pending", "confirmed", "processing", "shipped"):
            pending_orders += 1
        elif o_status == "delivered":
            delivered_orders += 1
        elif o_status == "cancelled":
            cancelled_orders += 1
            cancelled_order_amount += total

        is_verified_paid = p_status == "paid" and o_status != "cancelled"
        if is_verified_paid:
            verified_revenue += total
            if o_status == "delivered":
                delivered_revenue += total
        elif p_status == "pending" and o_status != "cancelled":
            pending_payment_amount += total

        # Populate time series (revenue only from verified paid orders)
        d_key = created_at.strftime("%Y-%m-%d")
        if d_key in daily_map:
            daily_map[d_key]["orders"] += 1
            if is_verified_paid:
                daily_map[d_key]["revenue"] = round(daily_map[d_key]["revenue"] + total, 2)

        iso = created_at.isocalendar()
        wk_key = f"{iso.year}-W{iso.week:02d}"
        if wk_key in weekly_map:
            weekly_map[wk_key]["orders"] += 1
            if is_verified_paid:
                weekly_map[wk_key]["revenue"] = round(weekly_map[wk_key]["revenue"] + total, 2)

        m_key = created_at.strftime("%Y-%m")
        if m_key in monthly_map:
            monthly_map[m_key]["orders"] += 1
            if is_verified_paid:
                monthly_map[m_key]["revenue"] = round(monthly_map[m_key]["revenue"] + total, 2)

        if o_status != "cancelled":
            for item in order.get("items", []):
                pid = str(item.get("product_id", item.get("product_name", "")))
                entry = product_sales[pid]
                entry["product_name"] = item.get("product_name", "Unknown")
                entry["units_sold"] += int(item.get("quantity", 0))
                if is_verified_paid:
                    entry["revenue"] = round(entry["revenue"] + float(item.get("line_total", 0.0)), 2)

    low_stock_products: List[Dict[str, Any]] = []
    for p in products:
        threshold = int(p.get("low_stock_threshold", 10))
        stock = int(p.get("stock_quantity", 0))
        if p.get("is_active", True) and stock <= threshold:
            low_stock_products.append(
                {
                    "id": str(p["_id"]),
                    "name": p["name"],
                    "sku": p.get("sku", ""),
                    "stock_quantity": stock,
                    "low_stock_threshold": threshold,
                }
            )
    low_stock_products.sort(key=lambda x: x["stock_quantity"])

    best_selling = sorted(
        product_sales.values(),
        key=lambda x: (x["units_sold"], x["revenue"]),
        reverse=True,
    )[:6]

    recent_orders = sorted(
        orders,
        key=lambda x: _as_utc(x.get("created_at")),
        reverse=True,
    )[:8]

    return {
        "summary": {
            "total_revenue": round(verified_revenue, 2),
            "delivered_revenue": round(delivered_revenue, 2),
            "pending_payment_amount": round(pending_payment_amount, 2),
            "cancelled_order_amount": round(cancelled_order_amount, 2),
            "total_orders": total_orders,
            "pending_orders": pending_orders,
            "delivered_orders": delivered_orders,
            "cancelled_orders": cancelled_orders,
            "total_products": len(products),
            "total_customers": total_customers,
            "low_stock_count": len(low_stock_products),
        },
        "charts": {
            "daily_sales": [
                {"label": k, "revenue": v["revenue"], "orders": v["orders"]}
                for k, v in daily_map.items()
            ],
            "weekly_sales": [
                {"label": k, "revenue": v["revenue"], "orders": v["orders"]}
                for k, v in weekly_map.items()
            ],
            "monthly_sales": [
                {"label": k, "revenue": v["revenue"], "orders": v["orders"]}
                for k, v in monthly_map.items()
            ],
            "order_status_distribution": status_counts,
            "payment_status_distribution": payment_status_counts,
            "best_selling_products": best_selling,
        },
        "low_stock_products": low_stock_products[:10],
        "recent_orders": [
            {
                "id": str(o["_id"]),
                "order_number": o["order_number"],
                "customer_name": o["customer_name"],
                "mobile_number": o["mobile_number"],
                "final_total": o["final_total"],
                "payment_method": o["payment_method"],
                "payment_status": o["payment_status"],
                "order_status": o["order_status"],
                "created_at": _as_utc(o.get("created_at")).isoformat(),
            }
            for o in recent_orders
        ],
    }
