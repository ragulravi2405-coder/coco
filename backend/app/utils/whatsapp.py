from typing import Any, Dict, List
from urllib.parse import quote

from app.config import get_settings


def build_whatsapp_order_url(
    order_number: str,
    customer_name: str,
    mobile_number: str,
    shipping_address: Dict[str, Any],
    items: List[Dict[str, Any]],
    subtotal: float,
    total_discount: float,
    shipping_charge: float,
    final_total: float,
) -> str:
    """Generate a properly URL-encoded WhatsApp order redirect URL."""
    settings = get_settings()
    phone = settings.WHATSAPP_BUSINESS_NUMBER

    lines = [
        "Hello TerraLeaf EcoStore!",
        f"I would like to confirm my order: *{order_number}*",
        "",
        "*Order Summary:*",
    ]

    for idx, item in enumerate(items, start=1):
        lines.append(
            f"{idx}. {item['product_name']} x {item['quantity']} — ₹{item['unit_price']:.2f} (₹{item['line_total']:.2f})"
        )

    lines.append("")
    lines.append(f"Subtotal: ₹{subtotal:.2f}")
    if total_discount > 0:
        lines.append(f"You Saved: ₹{total_discount:.2f}")
    shipping_str = "FREE" if shipping_charge == 0 else f"₹{shipping_charge:.2f}"
    lines.append(f"Shipping: {shipping_str}")
    lines.append(f"*Total Payable: ₹{final_total:.2f}*")
    lines.append("Payment Method: WhatsApp / Manual Payment (Pending)")
    lines.append("")
    lines.append("*Customer & Delivery Details:*")
    lines.append(f"Name: {customer_name}")
    lines.append(f"Mobile: {mobile_number}")

    addr_parts = [shipping_address.get("address_line", "")]
    if shipping_address.get("landmark"):
        addr_parts.append(f"Landmark: {shipping_address['landmark']}")
    addr_parts.append(
        f"{shipping_address.get('city', '')}, {shipping_address.get('state', '')} - {shipping_address.get('pin_code', '')}"
    )
    lines.append(f"Address: {', '.join([p for p in addr_parts if p])}")

    message = "\n".join(lines)
    encoded_message = quote(message, safe="")
    return f"https://wa.me/{phone}?text={encoded_message}"
