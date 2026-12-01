# ADR 0001: Package by feature, with an app-agnostic core

- **Status:** Accepted
- **Date:** Day 9 (S0 step 4)

## Context
The first layout grouped code by layer (`api/`, `services/`, `domain/`, `repositories/`). With one feature it was fine. With the planned features (catalog, cart, orders, payments, ...) every change to one feature would touch 4–5 folders, and the generic plumbing (logging, health, DB pool, request IDs) was mixed with store-specific code, so it couldn't serve as a clean model for other projects.

## Decision
- `store/core/`: app-agnostic building blocks (db, uow, errors, problems, health, middleware, logs, Base). Core takes plain values and never imports features, `models`, `config` or `main`.
- `store/models/`: every SQLAlchemy table in one package, imported by `models/__init__.py`. Tables relate across features, and Alembic must see all of them.
- `store/<feature>/`: one folder per feature with the same files: `endpoints`, `schemas`, `dependencies`, `service`, `repository`, `domain`, `errors`. Calls only go down: endpoints → service → domain ← repository.
- `store/main.py`: the composition root. Only it knows both config and core.
- Features use each other only through their services (later also events), never through another feature's repository or tables.
- The rules are enforced by `import-linter` contracts in `pyproject.toml` (pre-commit + CI).

## Consequences
- A feature change touches one folder (Common Closure Principle). Every feature has the same shape, so new ones are predictable.
- A feature can later be extracted into its own service with mechanical changes.
- Cost: more files per feature than a single `catalog.py`, and the boundary rules must be respected (the linter makes that automatic).

## Alternatives considered
- **Package by layer** (the first layout; also what FastAPI's "Bigger Applications" docs show): simple for small apps, but a feature spreads across many folders as the app grows.
- **Models inside each feature:** cleaner on paper, but cross-feature relationships and Alembic's need for one complete metadata make a central `models/` the common choice in large SQLAlchemy codebases.

## Sources
- polarsource/polar (`server/polar/`): ~50 feature packages with `endpoints.py`, `service.py`, `repository.py`, `schemas.py`; shared `kit/`; central `models/`.
- R. C. Martin, package principles (Common Closure Principle).
- import-linter documentation (forbidden and layers contracts).
