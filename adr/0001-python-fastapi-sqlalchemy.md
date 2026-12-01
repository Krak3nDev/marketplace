# 0001 — Python: FastAPI + SQLAlchemy + dishka instead of Node.js or Django

- **Status:** accepted
- **Date:** 2026-11-28

## Context
The course's reference platform is Node.js, the choice of stack is free but must be defended. The project is an
existing Python codebase (imported from the original repository) that is being brought to the course's requirements.

## Decision Drivers (my reasons)
- Python is my main language.
- Good infrastructure: SQLAlchemy as the ORM allows **imperative mapping** (domain dataclasses stay free of the ORM)
  and gives a **unit of work out of the box**; mature DI frameworks (dishka); FastAPI as a micro-framework.
- I prefer **control** over a combine: control gives more quality and lets me choose the architecture I need.
- With LLM code generation, writing the extra wiring a micro-framework needs is not a problem.

## Considered Options
- **Python + FastAPI + SQLAlchemy + dishka** — pros: all of the above; strict mypy covers the whole stack.
  Cons: not the course's reference platform; more wiring than a full framework.
- **Django** — pros: batteries included. Cons: a combine; the ORM couples models to the framework (no imperative
  mapping onto plain domain classes), its structure dictates the architecture — no sense taking it.
- **Node.js** (the course's reference) — pros: the course's examples and tools apply as is. Cons: not my main
  language; the existing codebase is Python.

## Decision
Chosen: Python with FastAPI, SQLAlchemy 2 (imperative mapping), Alembic and dishka, because it is my main language and
its stack lets me keep the domain free of the framework and choose the architecture myself.

## Consequences
- The architecture (vertical modules, CQRS, sum types) is chosen by me, not imposed by a framework; the price is
  explicit wiring in `main/di`.
- The course notes that a stack with its own profile subject (Python) should be reported to the department.
