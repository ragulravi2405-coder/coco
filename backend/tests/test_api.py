"""End-to-end automated API & security test suite for TerraLeaf EcoStore."""
import hashlib
import hmac
import os
import sys
from pathlib import Path
from unittest.mock import patch

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient

# Ensure backend package is importable and mock DB is enabled for isolated tests
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ["USE_MOCK_DB"] = "true"
os.environ["RAZORPAY_KEY_ID"] = "rzp_test_key_id"
os.environ["RAZORPAY_KEY_SECRET"] = "rzp_test_secret_123456"
os.environ["RATE_LIMIT_LOGIN_PER_MIN"] = "200"
os.environ["RATE_LIMIT_CHECKOUT_PER_MIN"] = "200"
os.environ["RATE_LIMIT_GENERAL_PER_MIN"] = "500"

from app.config import get_settings

get_settings.cache_clear()

from app.database import close_mongo_connection, connect_to_mongo, get_database
from app.main import create_app
from app.models.collections import ADMINS_COLLECTION, utc_now
from app.services.seed_service import seed_initial_catalog
from app.utils.security import hash_password


@pytest_asyncio.fixture
async def client():
    await connect_to_mongo(mock=True)
    db = get_database()
    await seed_initial_catalog()
    await db[ADMINS_COLLECTION].insert_one(
        {
            "username": "admin",
            "password_hash": hash_password("StrongEcoPass123!"),
            "role": "admin",
            "is_active": True,
            "created_at": utc_now(),
        }
    )

    app = create_app()
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://testserver") as ac:
        yield ac

    await close_mongo_connection()


async def _admin_headers(client: AsyncClient) -> dict:
    resp = await client.post(
        "/api/admin/login",
        json={"username": "admin", "password": "StrongEcoPass123!"},
    )
    assert resp.status_code == 200, resp.text
    token = resp.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


@pytest.mark.asyncio
async def test_admin_auth_and_route_protection(client: AsyncClient):
    # Unauthenticated access must be blocked
    r_unauth = await client.get("/api/admin/analytics")
    assert r_unauth.status_code == 401

    # Wrong password rejected
    r_bad = await client.post(
        "/api/admin/login",
        json={"username": "admin", "password": "WrongPassword99"},
    )
    assert r_bad.status_code == 401

    # Valid login succeeds
    headers = await _admin_headers(client)
    r_me = await client.get("/api/admin/me", headers=headers)
    assert r_me.status_code == 200
    assert r_me.json()["username"] == "admin"


@pytest.mark.asyncio
async def test_product_crud_discount_and_storefront_filters(client: AsyncClient):
    headers = await _admin_headers(client)

    # Create product with auto discount calculation (400 -> 300 = 25%)
    create_resp = await client.post(
        "/api/admin/products",
        headers=headers,
        json={
            "name": "Organic Vetiver Bath Scrubber",
            "sku": "TL-VET-901",
            "category_name": "Natural Cleaning",
            "short_description": "Handcrafted cooling vetiver root scrubber.",
            "description": "100% natural vetiver root bath scrubber woven with organic cotton thread.",
            "original_price": 400.0,
            "selling_price": 300.0,
            "stock_quantity": 20,
            "low_stock_threshold": 5,
            "is_featured": True,
            "is_active": True,
        },
    )
    assert create_resp.status_code == 201, create_resp.text
    prod = create_resp.json()["product"]
    assert prod["discount_percentage"] == 25.0
    pid = prod["id"]

    # Edit product price & stock
    edit_resp = await client.put(
        f"/api/admin/products/{pid}",
        headers=headers,
        json={"selling_price": 200.0, "stock_quantity": 12},
    )
    assert edit_resp.status_code == 200
    assert edit_resp.json()["product"]["discount_percentage"] == 50.0
    assert edit_resp.json()["product"]["stock_quantity"] == 12

    # Storefront search & sort
    search_resp = await client.get("/api/products?search=Vetiver&sort=price_asc")
    assert search_resp.status_code == 200
    assert any(p["id"] == pid for p in search_resp.json()["items"])

    # Delete product
    del_resp = await client.delete(f"/api/admin/products/{pid}", headers=headers)
    assert del_resp.status_code == 200
    assert del_resp.json()["deleted"] is True


@pytest.mark.asyncio
async def test_whatsapp_order_stock_snapshot_idempotency_and_profile_security(client: AsyncClient):
    headers = await _admin_headers(client)
    prods = (await client.get("/api/products")).json()["items"]
    target = prods[0]
    initial_stock = target["stock_quantity"]

    order_payload = {
        "customer_name": "Meera Nair",
        "mobile_number": "9876543210",
        "shipping_address": {
            "address_line": "14 Green Valley Road, RS Puram",
            "landmark": "Near Eco Park",
            "city": "Coimbatore",
            "state": "Tamil Nadu",
            "pin_code": "641002",
        },
        "items": [{"product_id": target["id"], "quantity": 2}],
        "payment_method": "whatsapp_manual",
        "idempotency_key": "idem-wa-test-001",
    }

    r1 = await client.post("/api/orders", json=order_payload)
    assert r1.status_code == 201, r1.text
    body = r1.json()
    order = body["order"]
    access_token = body["customer_access_token"]

    assert order["payment_method"] == "whatsapp_manual"
    assert order["payment_status"] == "pending"
    assert body["whatsapp_url"].startswith("https://wa.me/919514701296?text=")
    assert order["order_number"] in body["whatsapp_url"]

    # Duplicate submission with same idempotency_key must NOT create a second order or double-deduct stock
    r_dup = await client.post("/api/orders", json=order_payload)
    assert r_dup.status_code == 201
    assert r_dup.json()["duplicate"] is True
    assert r_dup.json()["order"]["id"] == order["id"]

    # Verify stock deducted exactly once
    updated_prod = (await client.get(f"/api/products/{target['id']}")).json()["product"]
    assert updated_prod["stock_quantity"] == initial_stock - 2

    # Overselling protection: requesting more than remaining stock must fail with 409
    oversell_payload = {
        **order_payload,
        "idempotency_key": "idem-oversell-002",
        "items": [{"product_id": target["id"], "quantity": initial_stock}],
    }
    r_over = await client.post("/api/orders", json=oversell_payload)
    assert r_over.status_code == 409

    # Snapshot preservation: edit product name/price, verify order keeps original snapshot
    await client.put(
        f"/api/admin/products/{target['id']}",
        headers=headers,
        json={"name": "Renamed Product Later", "selling_price": 99.0},
    )
    admin_order = (await client.get(f"/api/admin/orders/{order['id']}", headers=headers)).json()["order"]
    assert admin_order["items"][0]["product_name"] == target["name"]
    assert admin_order["items"][0]["unit_price"] == target["selling_price"]

    # Customer Profile Security: mobile number alone / wrong token MUST fail
    r_bad_profile = await client.post(
        "/api/customers/profile",
        json={"access_token": "TL-invalid-token-xyz", "mobile_number": "9876543210"},
    )
    assert r_bad_profile.status_code == 401

    # Valid access token succeeds
    r_good_profile = await client.post(
        "/api/customers/profile",
        json={"access_token": access_token, "mobile_number": "9876543210"},
    )
    assert r_good_profile.status_code == 200
    assert len(r_good_profile.json()["orders"]) == 1

    # Admin cancellation restores stock
    r_cancel = await client.patch(
        f"/api/admin/orders/{order['id']}/status",
        headers=headers,
        json={"order_status": "cancelled", "note": "Customer requested cancellation"},
    )
    assert r_cancel.status_code == 200
    after_cancel = (await client.get(f"/api/products/{target['id']}")).json()["product"]
    assert after_cancel["stock_quantity"] == initial_stock


@pytest.mark.asyncio
async def test_razorpay_verification_and_analytics_accuracy(client: AsyncClient):
    headers = await _admin_headers(client)
    prods = (await client.get("/api/products")).json()["items"]
    target = prods[1]

    fake_rp_order = {
        "razorpay_order_id": "order_RzpTest12345",
        "amount": int(round(target["selling_price"] * 2 * 100)),
        "currency": "INR",
        "key_id": "rzp_test_key_id",
    }

    with patch("app.services.order_service.create_razorpay_order", return_value=fake_rp_order):
        r_order = await client.post(
            "/api/orders",
            json={
                "customer_name": "Arjun Kumar",
                "mobile_number": "9123456789",
                "shipping_address": {
                    "address_line": "88 Anna Nagar East",
                    "city": "Chennai",
                    "state": "Tamil Nadu",
                    "pin_code": "600102",
                },
                "items": [{"product_id": target["id"], "quantity": 2}],
                "payment_method": "razorpay",
                "idempotency_key": "idem-rzp-001",
            },
        )
    assert r_order.status_code == 201, r_order.text
    order = r_order.json()["order"]

    # Before verification, verified revenue must be 0
    ana_before = (await client.get("/api/admin/analytics", headers=headers)).json()
    assert ana_before["summary"]["total_revenue"] == 0.0
    assert ana_before["summary"]["pending_payment_amount"] == order["final_total"]

    # Forged signature must be rejected
    r_forged = await client.post(
        "/api/payments/razorpay/verify",
        json={
            "order_id": order["id"],
            "razorpay_order_id": "order_RzpTest12345",
            "razorpay_payment_id": "pay_Test99999",
            "razorpay_signature": "forged_invalid_signature_1234567890",
        },
    )
    assert r_forged.status_code == 400

    # Valid HMAC-SHA256 signature must verify and mark paid + confirmed
    valid_sig = hmac.new(
        b"rzp_test_secret_123456",
        b"order_RzpTest12345|pay_Test99999",
        hashlib.sha256,
    ).hexdigest()

    r_verify = await client.post(
        "/api/payments/razorpay/verify",
        json={
            "order_id": order["id"],
            "razorpay_order_id": "order_RzpTest12345",
            "razorpay_payment_id": "pay_Test99999",
            "razorpay_signature": valid_sig,
        },
    )
    assert r_verify.status_code == 200, r_verify.text
    assert r_verify.json()["verified"] is True
    assert r_verify.json()["order"]["payment_status"] == "paid"
    assert r_verify.json()["order"]["order_status"] == "confirmed"

    # Re-verifying same payment is idempotent (no double-counting)
    r_verify_again = await client.post(
        "/api/payments/razorpay/verify",
        json={
            "order_id": order["id"],
            "razorpay_order_id": "order_RzpTest12345",
            "razorpay_payment_id": "pay_Test99999",
            "razorpay_signature": valid_sig,
        },
    )
    assert r_verify_again.status_code == 200
    assert r_verify_again.json()["already_verified"] is True

    # Analytics must now include verified revenue
    ana_after = (await client.get("/api/admin/analytics", headers=headers)).json()
    assert ana_after["summary"]["total_revenue"] == order["final_total"]
    assert ana_after["summary"]["pending_payment_amount"] == 0.0
