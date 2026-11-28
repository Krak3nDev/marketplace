# Spec format

One page per task: Task 1 at the repository root (`spec.md`), later tasks in `tasks/taskN/spec.md`; committed
**before** the work it describes (or, if late, as the target the current changes must reach); changed by commit when
the criteria change (a criterion that exists only in DEFENSE or a chat does not exist).

1. **Намір / Що і навіщо** — the problem, for whom, what matters; my own words are quoted.
2. **Критерії прийняття** — numbered scenarios, each observable through the API and pointing to the tests that
   check it.
3. **Модулі та взаємодія** — which module uses which and why (diagrams in `docs/architecture.md`).
4. **Дані та зв'язки** — ER (fields and constraints in `docs/data-model.md`).
5. **Як оновлюються дані** — per scenario, verified by `test_data_changes_per_scenario`, not written from memory.
6. **Поза обсягом** — what is deliberately not done, and why.
7. **Інженерні критерії** — the quality bar (see `standards/quality-gates.md`).

Sections 3–5 may be a one-line link when the details live in `docs/`: details that do not fit one page go to `docs/`
and are linked, not pasted.
