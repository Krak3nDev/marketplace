# Task 4 evidence: staging on Render, a deploy after green CI, the switch without failed requests

Staging: <https://marketplace-staging-sn2r.onrender.com> (API under `/api`, docs at `/api/docs`). Render Blueprint
`marketplace-staging` (`render.yaml`), linked to `task4/ci-cd` until the stack is merged into `main`.

## A deploy waits for CI (`autoDeployTrigger: checksPass`), 2026-12-01 (UTC)
Three pushes to `task4/ci-cd`; each deployed only after all eight checks of that commit were green.
| Commit | Pushed | Last of the 8 checks done (all success) | `/api/version` switches |
|---|---|---|---|
| `21c1820` | 10:57:32 | 10:59:30 | 11:00:13 (+43 s) |
| `abd452d` | 11:10:56 | 11:12:58 | 11:13:42 (+44 s) |
| `b23033c` | 11:14:56 | 11:17:08 | 11:17:53 (+45 s) |

## The switch: no failed request (blue-green via `healthCheckPath: /api/ready`)
`/api/ready` and `/api/version` polled once a second from 10:59:25 to 11:19:24 UTC, through all three deploys:
**922 samples, 0 not 200**. Changes seen:
```
10:59:25 ready=200 version=ee55b6c
11:00:13 ready=200 version=21c1820
11:13:42 ready=200 version=abd452d
11:17:53 ready=200 version=b23033c
```
Each time the old version answered until the new one was ready, and the version changed between two successful
samples (e.g. 11:13:41 `21c1820` → 11:13:42 `abd452d`).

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
