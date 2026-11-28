"""`make logs-demo`: the real server's log, every line with its business-process id (Task 2 evidence).

Starts a throwaway PostgreSQL in Docker (a free port, never 5432-5434), migrates it, starts the API the way it is
deployed (the `marketplace` console script = uvicorn with logging.json), sends the main scenarios plus failing
requests, stops the database to get a 500, stops the server and writes everything the server printed to
docs/evidence/task2-log-sample.txt. Exits non-zero if a line has no `[bp=` or if a secret reached the log.
"""

import hashlib
import hmac
import json
import os
import re
import secrets
import shutil
import signal
import socket
import subprocess
import sys
import time
import uuid
from collections.abc import Callable
from pathlib import Path
from typing import Final

import httpx

ROOT: Final = Path(__file__).resolve().parents[1]
EVIDENCE: Final = ROOT / "docs" / "evidence" / "task2-log-sample.txt"
BP_HEADER: Final = "X-Business-Process-Id"
WEBHOOK_SECRET: Final = f"demo-webhook-{secrets.token_hex(4)}"
PASSWORD: Final = f"demo-password-{secrets.token_hex(4)}"
RESERVED_PORTS: Final = range(5432, 5435)


def _free_port() -> int:
    while True:
        with socket.socket() as probe:
            probe.bind(("127.0.0.1", 0))
            port = int(probe.getsockname()[1])
        if port not in RESERVED_PORTS:
            return port


def _wait(what: str, ready: Callable[[], bool], seconds: float = 60) -> None:
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        if ready():
            return
        time.sleep(0.5)
    raise SystemExit(f"logs-demo: {what} did not become ready in {seconds:.0f} s")


def main() -> int:
    if shutil.which("docker") is None:
        raise SystemExit("logs-demo: docker is required (a throwaway PostgreSQL is started)")
    database = f"marketplace-logs-demo-{secrets.token_hex(3)}"
    db_port, api_port = _free_port(), _free_port()
    env = {
        **os.environ,
        "MARKETPLACE_STORAGE": "postgres",
        "POSTGRES_HOST": "127.0.0.1",
        "POSTGRES_PORT": str(db_port),
        "POSTGRES_USER": "demo",
        "POSTGRES_PASSWORD": f"db-{secrets.token_hex(4)}",
        "POSTGRES_DB": "marketplace",
        "PAYMENT_WEBHOOK_SECRET": WEBHOOK_SECRET,
        "HOST": "127.0.0.1",
        "PORT": str(api_port),
        "NO_COLOR": "1",  # colorlog: plain text in the evidence file
    }
    subprocess.run(
        [
            "docker", "run", "-d", "--rm", "--name", database,
            "-e", f"POSTGRES_USER={env['POSTGRES_USER']}", "-e", f"POSTGRES_PASSWORD={env['POSTGRES_PASSWORD']}",
            "-e", "POSTGRES_DB=marketplace", "-p", f"127.0.0.1:{db_port}:5432", "postgres:16.4-alpine",
        ],
        check=True, capture_output=True,
    )  # fmt: skip
    server: subprocess.Popen[bytes] | None = None
    try:
        _wait("PostgreSQL", lambda: _migrated(env))
        entry_point = shutil.which("marketplace")
        if entry_point is None:
            raise SystemExit("logs-demo: the `marketplace` console script is not installed (uv sync)")
        log = EVIDENCE.with_suffix(".raw")
        with log.open("wb") as output:
            server = subprocess.Popen([entry_point], env=env, stdout=output, stderr=subprocess.STDOUT)
            base = f"http://127.0.0.1:{api_port}/api"
            _wait("the API", lambda: _answers(f"{base}/health"))
            responses = _scenarios(base, stop_database=lambda: _stop(database))
            server.send_signal(signal.SIGINT)
            server.wait(timeout=30)
        text = log.read_text(encoding="utf-8")
        log.unlink()
    finally:
        if server is not None and server.poll() is None:
            server.kill()
        _stop(database)
    EVIDENCE.write_text(text, encoding="utf-8")
    return _check(text, responses)


def _migrated(env: dict[str, str]) -> bool:
    result = subprocess.run(
        [sys.executable, "-m", "alembic", "upgrade", "head"], cwd=ROOT, env=env, capture_output=True, check=False
    )
    return result.returncode == 0


def _answers(url: str) -> bool:
    try:
        return httpx.get(url, timeout=1).status_code == 200
    except httpx.HTTPError:
        return False


def _stop(container: str) -> None:
    subprocess.run(["docker", "stop", container], capture_output=True, check=False)


def _signed(body: bytes) -> dict[str, str]:
    signature = hmac.new(WEBHOOK_SECRET.encode(), body, hashlib.sha256).hexdigest()
    return {"Content-Type": "application/json", "X-Payment-Signature": signature}


type Json = dict[str, object]


class Session:
    """One actor (seller, buyer, payment provider) with its own cookies; remembers every response."""

    def __init__(self, base: str, done: list[tuple[str, httpx.Response]]) -> None:
        self._client = httpx.Client(base_url=base)
        self._done = done

    def call(
        self,
        label: str,
        method: str,
        url: str,
        *,
        json: Json | None = None,
        params: dict[str, int] | None = None,
        content: bytes | None = None,
        headers: dict[str, str] | None = None,
    ) -> httpx.Response:
        response = self._client.request(method, url, json=json, params=params, content=content, headers=headers)
        self._done.append((label, response))
        return response

    def close(self) -> None:
        self._client.close()


def _scenarios(base: str, *, stop_database: Callable[[], None]) -> list[tuple[str, httpx.Response]]:
    done: list[tuple[str, httpx.Response]] = []
    seller, buyer, provider = Session(base, done), Session(base, done), Session(base, done)
    for actor, email in ((seller, "seller@demo.example"), (buyer, "buyer@demo.example")):
        user: Json = {"first_name": "Demo", "last_name": "User", "email": email, "password": PASSWORD}
        actor.call("register", "POST", "/users/", json={**user, "phone": "+380501112233"})
        actor.call("log in", "POST", "/auth/login", json={"email": email, "password": PASSWORD})
    shop: Json = {"store_name": "Demo shop", "contact_info": "-", "return_policy": "-", "delivery_terms": "-"}
    seller.call("open shop", "POST", "/sellers/", json=shop)
    category = seller.call("category", "POST", "/categories/", json={"name": "Demo"}).json()["id"]
    product: Json = {"name": "Lamp", "description": None, "price": "25.00", "discount": 20, "stock_quantity": 3}
    product_id = seller.call("product", "POST", "/products/", json={**product, "category_id": category}).json()["id"]
    buyer.call("catalog", "GET", "/products/", params={"category_id": category})
    # a caller may pass its own uuid4 to follow one business process across systems
    own_id = {BP_HEADER: str(uuid.uuid4())}
    items: Json = {"items": [{"product_id": product_id, "quantity": 2}]}
    order_id = buyer.call("checkout (caller's id)", "POST", "/orders/checkout", json=items, headers=own_id).json()["id"]
    too_many: Json = {"items": [{"product_id": product_id, "quantity": 5}]}
    buyer.call("checkout over stock -> 409", "POST", "/orders/checkout", json=too_many)
    paid = json.dumps({"order_id": order_id, "transaction_id": "tx-demo-1", "amount": "40.00"}).encode()
    forged = {"Content-Type": "application/json", "X-Payment-Signature": "0" * 64}
    provider.call("webhook bad signature -> 401", "POST", "/payments/webhook", content=paid, headers=forged)
    provider.call("webhook paid", "POST", "/payments/webhook", content=paid, headers=_signed(paid))
    provider.call("webhook repeated", "POST", "/payments/webhook", content=paid, headers=_signed(paid))
    seller.call("fulfil", "POST", f"/orders/{order_id}/fulfill", json={"tracking_number": "TRK-DEMO"})
    buyer.call("my orders", "GET", "/orders/me")
    seller.call("stats", "GET", "/orders/stats/statuses")
    stop_database()
    buyer.call("database down -> 500", "GET", "/orders/me")
    for actor in (seller, buyer, provider):
        actor.close()
    return done


def _check(text: str, responses: list[tuple[str, httpx.Response]]) -> int:
    lines = [line for line in text.splitlines() if line.strip()]
    problems = [f"no business-process id: {line}" for line in lines if not re.search(r"\[bp=[^\]]+\]", line)]
    cookies = [value for _, response in responses for value in response.cookies.values()]
    for secret in (PASSWORD, WEBHOOK_SECRET, *cookies):
        problems += [f"a secret reached the log: {line}" for line in lines if secret in line]
    print(f"{'request':<32} {'status':>6}  business-process id                 lines")
    for label, response in responses:
        process = response.headers.get(BP_HEADER, "")
        count = sum(f"[bp={process}]" in line for line in lines) if process else 0
        print(f"{label:<32} {response.status_code:>6}  {process:<36} {count}")
        if not process or not count:
            problems.append(f"{label}: no {BP_HEADER} header or no log line with it")
    print(f"\n{len(lines)} lines -> {EVIDENCE.relative_to(ROOT)}")
    for problem in problems:
        print(f"FAIL {problem}", file=sys.stderr)
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
