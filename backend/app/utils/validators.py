import html
import re
from typing import Optional


_SLUG_RE = re.compile(r"[^a-z0-9]+")
_PHONE_CLEAN_RE = re.compile(r"[^\d]")
_PIN_RE = re.compile(r"^\d{6}$")


def sanitize_text(value: Optional[str], max_length: int = 2000) -> str:
    """Strip unsafe control chars and escape HTML tags to prevent stored XSS."""
    if value is None:
        return ""
    cleaned = str(value).strip()
    cleaned = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]", "", cleaned)
    cleaned = html.escape(cleaned, quote=False)
    return cleaned[:max_length]


def normalize_mobile(mobile: str) -> str:
    """Normalize Indian/international mobile numbers to digits (10-13 digits)."""
    digits = _PHONE_CLEAN_RE.sub("", str(mobile or ""))
    if len(digits) == 12 and digits.startswith("91"):
        digits = digits[2:]
    elif len(digits) == 11 and digits.startswith("0"):
        digits = digits[1:]
    if len(digits) < 10 or len(digits) > 13:
        raise ValueError("Please enter a valid 10-digit mobile number.")
    return digits


def validate_pin_code(pin_code: str) -> str:
    cleaned = str(pin_code or "").strip()
    if not _PIN_RE.match(cleaned):
        raise ValueError("Please enter a valid 6-digit PIN code.")
    return cleaned


def slugify(text: str) -> str:
    slug = _SLUG_RE.sub("-", text.lower().strip()).strip("-")
    return slug or "item"


def calculate_discount_percentage(original_price: float, selling_price: float) -> float:
    if original_price <= 0 or selling_price >= original_price:
        return 0.0
    return round(((original_price - selling_price) / original_price) * 100, 1)
