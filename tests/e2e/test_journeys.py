"""User journeys over real HTTP against the running service (see conftest.py): what a client and the payment
provider actually go through, from registration to the seller's statistics.
"""

import json
import os
from dataclasses import dataclass
from datetime import UTC, datetime

import httpx
import pytest

from tests.e2e.conftest import Server
from tests.integration.fake_payment_provider import sign

pytestmark = pytest.mark.e2e

PASSWORD = "supersecret"


def _sign_up(client: httpx.Client, who: str) -> int:
    """Register and log in; the session lives in the client's cookie jar from here on."""
    email = f"{who}-{os.urandom(4).hex()}@example.com"
    registered = client.post(
        "/users/",
        json={"first_name": "E2e", "last_name": who, "email": email, "password": PASSWORD, "phone": "+380501112233"},
    )
    assert registered.status_code == 201, registered.text
    logged_in = client.post("/auth/login", json={"email": email, "password": PASSWORD})
    assert logged_in.status_code == 200, logged_in.text
    cookie = logged_in.headers["set-cookie"].lower()
    assert cookie.startswith("session_id=") and "httponly" in cookie
    user_id: int = registered.json()["id"]
    return user_id


@dataclass(frozen=True, slots=True)
class Listing:
    seller_id: int
    product_id: int


def _open_shop_with_one_product(seller: httpx.Client, *, price: str, discount: int, stock: int) -> Listing:
    user_id = _sign_up(seller, "seller")
    shop = seller.post(
        "/sellers/",
        json={
            "user_id": user_id,
            "store_name": f"E2E store {user_id}",
            "contact_info": "shop@example.com",
            "return_policy": "14 days",
            "delivery_terms": "2 days",
        },
    )
    assert shop.status_code == 201, shop.text
    category = seller.post("/categories/", json={"name": f"Kettles {user_id}"})
    assert category.status_code == 201, category.text
    product = seller.post(
        "/products/",
        json={
            "name": "Kettle",
            "description": "1.7 l",
            "price": price,
            "discount": discount,
            "stock_quantity": stock,
            "category_id": category.json()["id"],
        },
    )
    assert product.status_code == 201, product.text
    return Listing(seller_id=shop.json()["id"], product_id=product.json()["id"])


def _notify_payment(provider: httpx.Client, body: bytes, signature: str | None) -> httpx.Response:
    """What the provider sends: the signature is over these exact bytes, so the body is posted as is."""
    headers = {"Content-Type": "application/json"}
    if signature is not None:
        headers["X-Payment-Signature"] = signature
    return provider.post("/payments/webhook", content=body, headers=headers)


def _payment(order_id: int, amount: str, transaction_id: str) -> bytes:
    return json.dumps({"order_id": order_id, "transaction_id": transaction_id, "amount": amount}).encode()


def _order_status(buyer: httpx.Client, order_id: int) -> str:
    orders = buyer.get("/orders/me")
    assert orders.status_code == 200, orders.text
    status: str = next(order["status"] for order in orders.json() if order["id"] == order_id)
    return status


def _stock(client: httpx.Client, product_id: int) -> int:
    stock: int = client.get(f"/products/{product_id}").json()["stock_quantity"]
    return stock


def test_a_purchase_from_sign_up_to_the_sellers_statistics(server: Server) -> None:
    with server.client() as seller, server.client() as buyer, server.client() as provider, server.client() as guest:
        listing = _open_shop_with_one_product(seller, price="25.00", discount=20, stock=3)  # sells at 20.00

        product = guest.get(f"/products/{listing.product_id}")  # the catalog is public
        assert product.status_code == 200, product.text
        assert {key: product.json()[key] for key in ("price", "discount", "stock_quantity", "owner_id")} == {
            "price": 25.0,
            "discount": 20,
            "stock_quantity": 3,
            "owner_id": listing.seller_id,
        }

        _sign_up(buyer, "buyer")
        # the price sent by the client is ignored: only the catalog sets it
        checkout = buyer.post(
            "/orders/checkout", json={"items": [{"product_id": listing.product_id, "quantity": 2, "price": "0.01"}]}
        )
        assert checkout.status_code == 201, checkout.text
        order_id: int = checkout.json()["id"]
        [mine] = buyer.get("/orders/me").json()
        assert (mine["id"], mine["status"], mine["total_amount"], mine["items_count"]) == (
            order_id,
            "PENDING_PAYMENT",
            40.0,
            2,
        )
        assert _stock(guest, listing.product_id) == 1  # reserved at checkout

        body = _payment(order_id, "40.00", f"tx-e2e-{order_id}")
        paid = _notify_payment(provider, body, sign(server.webhook_secret, body))
        assert paid.status_code == 204, paid.text
        again = _notify_payment(provider, body, sign(server.webhook_secret, body))  # the provider retries
        assert again.status_code == 204, again.text
        assert _order_status(buyer, order_id) == "PAID"

        shipped = seller.post(f"/orders/{order_id}/fulfill", json={"tracking_number": "TRK-E2E-1"})
        assert shipped.status_code == 204, shipped.text
        assert _order_status(buyer, order_id) == "FULFILLED"

        statuses = seller.get("/orders/stats/statuses")
        assert statuses.json() == {"DRAFT": 0, "PENDING_PAYMENT": 0, "PAID": 0, "FULFILLED": 1, "CANCELLED": 0}
        revenue = seller.get("/orders/stats/daily-revenue", params={"days": 7})
        today = datetime.now(UTC).strftime("%Y-%m-%d")
        assert revenue.json() == [{"day": today, "revenue": 40.0, "orders": 1}]
        assert buyer.get("/orders/stats/statuses").status_code == 403  # the buyer has no shop

        assert buyer.post("/auth/logout").status_code == 200
        signed_out = buyer.get("/orders/me")
        assert (signed_out.status_code, signed_out.json()["code"]) == (401, "APP_AUTH_REQUIRED")


def test_a_forged_payment_is_refused_and_a_cancelled_order_gives_its_stock_back(server: Server) -> None:
    with server.client() as seller, server.client() as buyer, server.client() as provider, server.client() as guest:
        listing = _open_shop_with_one_product(seller, price="10.00", discount=0, stock=5)
        _sign_up(buyer, "buyer")
        checkout = buyer.post("/orders/checkout", json={"items": [{"product_id": listing.product_id, "quantity": 2}]})
        assert checkout.status_code == 201, checkout.text
        order_id: int = checkout.json()["id"]
        assert _stock(guest, listing.product_id) == 3

        body = _payment(order_id, "20.00", f"tx-forged-{order_id}")
        for signature in (sign("not-the-secret", body), None, "zz-not-hex"):
            forged = _notify_payment(provider, body, signature)
            assert forged.status_code == 401, forged.text
            assert forged.headers["content-type"].startswith("application/problem+json")
            assert forged.json()["code"] == "APP_PAYMENT_SIGNATURE_INVALID"
        # a valid signature over different bytes does not carry over to a tampered body
        tampered = _payment(order_id, "0.01", f"tx-forged-{order_id}")
        assert _notify_payment(provider, tampered, sign(server.webhook_secret, body)).status_code == 401
        assert _order_status(buyer, order_id) == "PENDING_PAYMENT"

        stranger = seller.post(f"/orders/{order_id}/cancel")  # someone else's order looks like a missing one
        assert (stranger.status_code, stranger.json()["code"]) == (404, "DOMAIN_ORDER_NOT_FOUND")
        assert buyer.post(f"/orders/{order_id}/cancel").status_code == 204
        assert _order_status(buyer, order_id) == "CANCELLED"
        assert _stock(guest, listing.product_id) == 5  # given back

        late = _notify_payment(provider, body, sign(server.webhook_secret, body))  # a real payment, too late
        assert (late.status_code, late.json()["code"]) == (409, "DOMAIN_ORDER_NOT_PAYABLE")
        assert _order_status(buyer, order_id) == "CANCELLED"
