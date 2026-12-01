# Task 4 evidence: staging on Render, a deploy after green CI, the switch without failed requests

Staging: <https://marketplace-staging-xnvu.onrender.com> (API under `/api`, docs at `/api/docs`). Render Blueprint
`marketplace-staging` (`render.yaml`), linked to `task4/ci-cd` until the stack is merged into `main`.

## A deploy waits for CI (`autoDeployTrigger: checksPass`), 2026-12-01 (UTC)
| Commit | CI started | Last of the 8 checks done (all success) | `/api/version` switches |
|---|---|---|---|
| `0bd863d` | 15:37:21 | 15:39:21 (Tests) | 15:40:03 (+42 s) |
| `e66252b` | 15:43:14 | 15:45:01 (Tests) | 15:45:57 (+56 s) |

## The switch: no failed request (blue-green via `healthCheckPath: /api/ready`)
`/api/ready` and `/api/version` polled once a second through both deploys: 15:38:23–15:42:03 (172 samples) and
15:42:58–15:47:59 (229 samples) UTC — **401 samples, 0 not 200**. The second switch:
```
15:42:58 ready=200 version=0bd863d
15:45:57 ready=200 version=e66252b
```
Each time the old version answered until the new one was ready, and the version changed between two successful
samples (15:40:01 → 15:40:03 `0bd863d`; 15:45:56 `0bd863d` → 15:45:57 `e66252b`).

## A user journey on staging over HTTPS (`make staging-smoke` → `scripts/staging_smoke.py`, the E2E path without the signed payment)
The payment webhook is signed with `PAYMENT_WEBHOOK_SECRET`, which Render generated and only the Dashboard shows, so
a real payment is not part of this run; a forged one is (401).
```
PASS seller: register 201
PASS seller: login 200 + HttpOnly cookie
PASS seller: open shop 201
PASS seller: category 201
PASS seller: product 201
PASS guest: product page is public
PASS buyer: register 201
PASS buyer: login 200 + HttpOnly cookie
PASS buyer: checkout 201
PASS price from the catalog with discount (2 × 18.00), client price ignored
PASS stock reserved 5 → 3
PASS seller cannot cancel the buyer's order (404)
PASS buyer: cancel 204
PASS stock returned 3 → 5
PASS buyer sees no shop stats (403)
PASS seller stats 200
PASS forged payment webhook 401
PASS business-process id header on responses
PASS buyer: logout
PASS after logout: 401 problem+json
20/20 passed
```
