import re
from fastapi import APIRouter, HTTPException, status
from pymongo import DESCENDING

from app.database import get_database
from app.models.collections import (
    CUSTOMERS_COLLECTION,
    NEWSLETTER_COLLECTION,
    ORDERS_COLLECTION,
    serialize_doc,
    utc_now,
)
from app.schemas.customer import CustomerProfileLookupRequest, NewsletterSubscribeRequest
from app.utils.security import hash_customer_token, verify_customer_token

router = APIRouter(prefix="/api", tags=["Customer Profile & Newsletter"])

_EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


@router.post("/customers/profile")
async def lookup_customer_profile(payload: CustomerProfileLookupRequest):
    """Secure customer profile & order history lookup.

    Requires a valid customer_access_token issued on order placement.
    Never exposes order history using mobile number alone.
    """
    db = get_database()
    token = payload.access_token.strip()
    token_hash = hash_customer_token(token)

    # 1. Try matching primary customer access token
    customer = await db[CUSTOMERS_COLLECTION].find_one({"access_token_hash": token_hash})

    if customer:
        if payload.mobile_number and customer.get("mobile_number") != payload.mobile_number:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Access key does not match the provided mobile number.",
            )
        cursor = (
            db[ORDERS_COLLECTION]
            .find({"customer_id": customer["_id"]})
            .sort([("created_at", DESCENDING)])
            .limit(50)
        )
        orders = []
        async for o in cursor:
            so = serialize_doc(o)
            so.pop("order_token_hash", None)
            orders.append(so)

        return {
            "customer": {
                "name": customer.get("name"),
                "mobile_number": customer.get("mobile_number"),
                "total_orders": len(orders),
                "default_address": customer.get("default_address"),
            },
            "orders": orders,
        }

    # 2. Fallback: scoped order-level token (for repeat customers who checked out on a new device)
    order_query = {"order_token_hash": token_hash}
    if payload.order_number:
        order_query["order_number"] = payload.order_number.strip().upper()
    if payload.mobile_number:
        order_query["mobile_number"] = payload.mobile_number

    matched_orders = (
        await db[ORDERS_COLLECTION]
        .find(order_query)
        .sort([("created_at", DESCENDING)])
        .to_list(length=50)
    )

    if not matched_orders:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=(
                "Invalid access key. For your privacy, order history cannot be viewed "
                "using a mobile number alone — please enter the Order Access Key given at checkout."
            ),
        )

    first = matched_orders[0]
    sanitized_orders = []
    for o in matched_orders:
        so = serialize_doc(o)
        so.pop("order_token_hash", None)
        sanitized_orders.append(so)

    return {
        "customer": {
            "name": first.get("customer_name"),
            "mobile_number": first.get("mobile_number"),
            "total_orders": len(sanitized_orders),
            "default_address": first.get("shipping_address"),
        },
        "orders": sanitized_orders,
    }


@router.post("/newsletter/subscribe", status_code=status.HTTP_201_CREATED)
async def subscribe_newsletter(payload: NewsletterSubscribeRequest):
    email = payload.email.strip().lower()
    if not _EMAIL_RE.match(email):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Please enter a valid email address.",
        )

    db = get_database()
    existing = await db[NEWSLETTER_COLLECTION].find_one({"email": email})
    if existing:
        return {"message": "You are already subscribed to TerraLeaf eco updates!"}

    await db[NEWSLETTER_COLLECTION].insert_one(
        {"email": email, "created_at": utc_now()}
    )
    return {"message": "Thank you for subscribing to TerraLeaf EcoStore!"}
