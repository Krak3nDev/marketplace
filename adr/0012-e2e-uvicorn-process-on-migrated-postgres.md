# 0012 — E2E tests: the service as a uvicorn process on a migrated PostgreSQL

- **Status:** accepted
- **Date:** 2026-11-28

## Context
Task 3 asks for unit, integration *and* E2E tests, with one command (`make test`) that starts the database,
runs the migrations, starts the service and runs every test. Until now every HTTP test ran the app inside the
test process (`httpx.ASGITransport`) on a schema built by `metadata.create_all`. That setup has no network, no
separate process, no startup from environment variables and no migrations, so it is not an E2E test.

## Decision Drivers
- The service must start the way it is deployed: its own process, configured only by its environment
  (`POSTGRES_*`, `PAYMENT_WEBHOOK_SECRET`), with the schema from `alembic upgrade head`.
- `make test` must stay one command, with Docker as the only external requirement, as for the integration tests.
- The deployment image and its pipeline belong to Task 4, which is done in parallel. Task 3 must not depend on it.

## Considered Options
- **In-process ASGI app (what the integration tests do)** — pros: fast, and the tests can open the app's DI
  container to look at the database. Cons: it is the integration level; nothing about process startup,
  configuration, sockets or migrations is tested.
- **uvicorn subprocess + PostgreSQL testcontainer + `alembic upgrade head`** — pros: the same entry point
  (`marketplace.main.web_entrypoint:main --factory`) and the same migrations as a deployment, a database of its
  own, real TCP and cookies; it adds about 10 s to `make test`. Cons: it runs from the source tree, not the
  built image; the server is a separate process, so `make coverage` does not measure it and mutmut cannot kill
  anything through it.
- **`docker compose up` with the built image** — pros: closest to production (the image, the non-root user).
  Cons: an image build in every `make test`; the compose file's backend runs `--reload` with the source
  mounted and reads `.env`, so it is a development setup, not the deployment; and it would tie Task 3 to the
  image Task 4 is changing.

## Decision
Chosen: a uvicorn subprocess on a PostgreSQL testcontainer migrated with `alembic upgrade head`, because the service
then starts the way it is deployed while `make test` stays one command and does not depend on the Task 4 image.

## Consequences
- `tests/e2e/`: a session fixture starts the container, migrates it (a subprocess, as in a deployment), starts uvicorn
  on a free port with an explicit environment, waits for `/api/health` and stops the process at the end. The tests
  are marked `e2e` (`make e2e`) and are part of `make test`; the integration tests also build their schema with
  `alembic upgrade head`.
- Two journeys cover the paths that matter most to the business: a full purchase (sign-up, shop, catalog,
  checkout, signed webhook and its retry, fulfilment, stats, logout) and the failure path (forged, missing or
  tampered signature, a stranger's cancel, stock given back on cancel, a payment that comes too late).
- The e2e tests check only what an HTTP client can see. Database details stay in the integration tests.
- Once Task 4 has a deployable image, the same journeys can be pointed at it (or at staging) by changing
  `base_url`. That would test the image as well.
