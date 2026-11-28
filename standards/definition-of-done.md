# Definition of Done (this project)

A task is done when **all** of these hold. It extends the course DoD (with AI).

**Artifacts**
- [ ] `spec.md` updated by commit **before** the work: intent, acceptance criteria → tests (`standards/spec-format.md`).
- [ ] `DEFENSE.md` for the task, one page, written by me.
- [ ] ADR for every key decision (`standards/adr-template.md`), only options really considered.
- [ ] Audit: top-3 places where the result diverged from the spec, each fixed by changing the input
      (spec, criterion, standard or rule), with the commit.
- [ ] AI trail: my prompts in `ai/NN-*.md` (spelling-corrected, raw text kept in history), my review feedback quoted
      there and in PR comments; commits made with AI carry
      `Co-Authored-By`.

**Code**
- [ ] Invalid states are unrepresentable: value objects for every constrained value, sum types for states,
      DB constraints for what the database stores.
- [ ] Expected outcomes are returned (frozen dataclasses, `match` + `assert_never`); exceptions only for the
      global handler.
- [ ] Reads are `*Query` → `TypedDict`; writes are `*Command` (`*Request` in, outcomes out).
- [ ] No explicit `Any`; no `# type: ignore` without a code.

**Proof**
- [ ] Every quality gate in `standards/quality-gates.md` is green locally (lefthook) and in CI.
- [ ] New behaviour has a test that fails without it; a fixed bug has a test that failed before the fix.
- [ ] One branch, one task, one PR; history not rewritten after it was shown; repository clean
      (no `.env`, build output, files without extensions except Dockerfile / Makefile / LICENSE).
