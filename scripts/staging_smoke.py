"""A user journey on staging over real HTTPS: the E2E path minus the signed payment (its secret lives only in Render).

    STAGING_URL=https://<service>.onrender.com uv run python scripts/staging_smoke.py     # make staging-smoke

Creates throwaway users (example.com) with a generated password that is never printed.
"""

import os
import secrets
import sys

import httpx

BASE = os.environ.get("STAGING_URL", "https://marketplace-staging-xnvu.onrender.com").rstrip("/") + "/api"
PASSWORD = secrets.token_urlsafe(12)  # a throwaway test password, never printed
results: list[tuple[str, bool, str]] = []


def check(name: str, ok: bool, detail: str = "") -> None:
    results.append((name, ok, detail))


def sign_up(client: httpx.Client, who: str) -> None:
    email = f"staging-{who}-{os.urandom(4).hex()}@example.com"
    r = client.post(
        "/users/",
        json={"first_name": "Smoke", "last_name": who, "email": email, "password": PASSWORD, "phone": "+380501112233"},
    )
    check(f"{who}: register 201", r.status_code == 201, str(r.status_code))
    r = client.post("/auth/login", json={"email": email, "password": PASSWORD})
    check(
        f"{who}: login 200 + HttpOnly cookie",
        r.status_code == 200 and "httponly" in r.headers.get("set-cookie", "").lower(),
        str(r.status_code),
    )


with (
    httpx.Client(base_url=BASE, timeout=60) as seller,
    httpx.Client(base_url=BASE, timeout=60) as buyer,
    httpx.Client(base_url=BASE, timeout=60) as guest,
):
    sign_up(seller, "seller")
    shop = seller.post(
        "/sellers/",
        json={
            "store_name": "Staging smoke shop",
            "contact_info": "shop@example.com",
            "return_policy": "14 days",
            "delivery_terms": "2 days",
        },
    )
    check("seller: open shop 201", shop.status_code == 201, shop.text[:80])
    cat = seller.post("/categories/", json={"name": f"Smoke {os.urandom(3).hex()}"})
    check("seller: category 201", cat.status_code == 201, str(cat.status_code))
    prod = seller.post(
        "/products/",
        json={
            "name": "Kettle",
            "description": "1.7 l",
            "price": "20.00",
            "discount": 10,
            "stock_quantity": 5,
            "category_id": cat.json()["id"],
        },
    )
    check("seller: product 201", prod.status_code == 201, str(prod.status_code))
    pid = prod.json()["id"]
    page = guest.get(f"/products/{pid}")
    check(
        "guest: product page is public",
        page.status_code == 200 and page.json()["stock_quantity"] == 5,
        str(page.status_code),
    )
    sign_up(buyer, "buyer")
    co = buyer.post("/orders/checkout", json={"items": [{"product_id": pid, "quantity": 2, "price": "0.01"}]})
    check("buyer: checkout 201", co.status_code == 201, co.text[:80])
    oid = co.json()["id"]
    [mine] = [o for o in buyer.get("/orders/me").json() if o["id"] == oid]
    check(
        "price from the catalog with discount (2 × 18.00), client price ignored",
        float(mine["total_amount"]) == 36.0 and mine["status"] == "PENDING_PAYMENT",
        str(mine["total_amount"]),
    )
    check("stock reserved 5 → 3", guest.get(f"/products/{pid}").json()["stock_quantity"] == 3)
    stranger = seller.post(f"/orders/{oid}/cancel")
    check("seller cannot cancel the buyer's order (404)", stranger.status_code == 404, str(stranger.status_code))
    check("buyer: cancel 204", buyer.post(f"/orders/{oid}/cancel").status_code == 204)
    check("stock returned 3 → 5", guest.get(f"/products/{pid}").json()["stock_quantity"] == 5)
    check("buyer sees no shop stats (403)", buyer.get("/orders/stats/statuses").status_code == 403)
    check("seller stats 200", seller.get("/orders/stats/statuses").status_code == 200)
    forged = guest.post(
        "/payments/webhook",
        content=b'{"order_id": 1, "transaction_id": "x", "amount": "1.00"}',
        headers={"X-Payment-Signature": "00" * 32},
    )
    check("forged payment webhook 401", forged.status_code == 401, str(forged.status_code))
    bp = guest.get("/products/").headers.get("x-business-process-id", "")
    check("business-process id header on responses", len(bp) == 32)
    check("buyer: logout", buyer.post("/auth/logout").status_code == 200)
    check("after logout: 401 problem+json", buyer.get("/orders/me").status_code == 401)

for name, ok, detail in results:
    print(("PASS " if ok else "FAIL ") + name + ("" if ok else f"  ({detail})"))
print(f"{sum(ok for _, ok, _ in results)}/{len(results)} passed")
sys.exit(0 if all(ok for _, ok, _ in results) else 1)
