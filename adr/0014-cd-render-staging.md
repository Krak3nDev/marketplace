# 0014 — Staging on Render: Docker web service + Render Postgres, deployed after CI passes

- **Status:** accepted
- **Date:** 2026-11-28

## Context
Task 4: a commit on `main` is deployed to a staging reachable from the internet; the CI runner gets no access to the
staging/prod database and there is no SSH from GitHub Actions; the new version gets no traffic until it is ready.
I asked: «Что нам подойдёт, и говорил ли преподаватель, где это можно взять?» (`ai/10-task4-ci-cd.md`). The AI
checked the assignment texts, the course intro, the announcements and the teacher's showcase repository: no provider
is named.

## Decision Drivers
- Free for a student account. (Checked on 2026-12-01: Render asks for a card to verify the account, a $1
  authorisation that is not charged; the plan itself is free.)
- Builds the existing `Dockerfile` from the repository; managed PostgreSQL next to it.
- Pull model: the platform watches the repository and deploys only after the GitHub checks pass, so CI holds no
  deploy credentials and never sees the database.
- Zero-downtime switch driven by a health check path (the readiness probe).

## Considered Options
- **Google Cloud Run + Neon Postgres** — pros: real blue-green with traffic split, generous free tiers, Neon does not
  expire, deploy from the repository via Cloud Build triggers. Cons: Cloud Run needs a billing account with a card
  for the free tier; two providers and two accounts to set up.
- **Fly.io (+ Fly Postgres)** — pros: Docker-native, `release_command` for migrations. Cons: a payment card is
  required even for the free allowance; deploy is `flyctl deploy` from Actions with an API token.
- **Render (free web service + free Postgres)** — pros: free (a card only to verify the account); Blueprint `render.yaml` in the repository;
  `autoDeployTrigger: checksPass`; `healthCheckPath` keeps the old instance serving until the new one answers 2xx;
  internal DB URL injected as `DATABASE_URL`. Cons: free Postgres expires 30 days after creation; the service sleeps
  after 15 min idle (cold start up to ~1 min); one instance; no Shell, one-off jobs or `preDeployCommand` on free.

## Decision
Chosen: Render (a Docker web service and a free Postgres from `render.yaml`), because it builds our Dockerfile, deploys
only after the GitHub checks pass without giving CI any credentials, and switches traffic on a health check.

## Consequences
- `render.yaml`: `autoDeployTrigger: checksPass`, `healthCheckPath: /api/ready`, the database closed to the internet;
  the account steps are in `docs/deploy.md`.
- CD depends on CI: a red check on `main` means no deploy (the old version keeps running).
- The database must be recreated every 30 days (Blueprint sync, migrations run on start, `seed` again); staging data
  is disposable.
- `seed`, `create-indexes`, `update-data` are run by hand from the student's machine with the same image (free plan:
  no jobs/shell); never from CI.
- Revisit for prod: a paid instance (no sleep, `preDeployCommand`, more than one instance) or Cloud Run if a billing
  account becomes available.
