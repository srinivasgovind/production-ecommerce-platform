# Store

A production-grade e-commerce platform, built step by step from a 10-product store to a system designed for 1M+ products and users, with an AI shopping assistant on top.

> 🚧 **Status:** S0, the store monolith (skeleton, config + JSON logs, Postgres + migrations done). The README grows with every stage: architecture diagrams, measured results and design decisions are added as they are built.

## Why this project
Most tutorials stop at "it works on my laptop". This project goes further: every stage is **built, deliberately broken (load tests, failures, race conditions), fixed and measured**, the way production systems are run.

## Roadmap
- [x] **F0** Foundations: Git, HTTP, SQL, Docker, Python internals, testing
- [ ] **S0** Store monolith: FastAPI + PostgreSQL, tests, CI
- [ ] **S1** First real deploy on AWS with CI/CD
- [ ] **S2** Payments, concurrency and a flash sale (10K users, zero overselling)
- [ ] **S3** Cloud scale (100K users): caching, search, Terraform
- [ ] **S4** Microservices and event-driven design with Kafka (1M users)
- [ ] **S5** Platform scale: Kubernetes (EKS), multi-region, Black Friday readiness
- [ ] **S6** Amazon-level system design
- [ ] **S7** AI layer: RAG product search and a customer-support agent

## Tech stack (planned)
Python 3.12 · FastAPI · PostgreSQL · Redis · Docker · GitHub Actions · AWS · Terraform · Kafka · Kubernetes · Prometheus · Grafana · OpenTelemetry

## Project layout
```
src/store/
├── main.py        # composition root: app factory + lifespan
├── config.py      # settings from env vars, validated at startup
├── core/          # app-agnostic: db pool, unit of work, errors (RFC 9457), health, middleware, logging
├── models/        # all database tables (one place, for Alembic)
└── catalog/       # feature: endpoints → service → domain ← repository
tests/unit/        # fast tests with in-memory fakes, no database
migrations/        # Alembic: versioned, lock-safe schema changes
docs/              # architecture.md (rules + how to add a feature), adr/ (decisions)
```
See [docs/architecture.md](docs/architecture.md) for the layer rules (enforced in CI by import-linter) and
[docs/adr/](docs/adr/) for why the code is shaped this way.

## Local setup
Requires [uv](https://docs.astral.sh/uv/) and Docker. uv installs the pinned Python (3.12) and exact dependencies from `uv.lock`.
```bash
cp .env.example .env             # then set DB_PASSWORD (any local value); .env is git-ignored
uv sync                          # create .venv with exact dependencies
uv run pre-commit install        # gitleaks, ruff, mypy before every commit
docker compose up -d             # Postgres 17 on 127.0.0.1:5432, data kept in a volume
uv run alembic upgrade head      # apply database migrations (safe to re-run)
uv run pytest                    # run the tests
uv run uvicorn store.main:app --reload --no-access-log   # API → http://127.0.0.1:8000/docs
```
`--no-access-log`: the app writes its own access line (with request ID and duration), so uvicorn's is off.

## Health endpoints
| Endpoint | Checks | Fails with | Used by |
|---|---|---|---|
| `GET /health` | nothing (process is alive) | — | restart decisions (liveness) |
| `GET /ready` | database `SELECT 1`, 1 s timeout | `503` + which check failed | load balancer routing (readiness) |

## Quality gates
Every commit (pre-commit) and every PR (GitHub Actions CI) runs: **gitleaks** (secrets), **ruff** (lint + format, plus security, pytest-style and blocking-call-in-async rules), **mypy --strict** (types), **import-linter** (architecture rules) and **pytest**. CI actions are pinned to commit SHAs and kept current by Dependabot.
