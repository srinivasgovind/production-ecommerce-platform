# ADR 0004: Schema changes must be safe on a large, live table

- **Status:** Accepted
- **Date:** Day 9 (S0 step 4)

## Context
Alembic autogenerate writes correct but generic SQL. On Postgres, some changes scan or rewrite every row while holding a strong lock (adding a foreign key or CHECK, creating an index, SET NOT NULL, changing a type). On a table with millions of rows that freezes reads or writes for minutes. A migration that waits for a lock also blocks every query queued behind it.

## Decision
Every migration is reviewed (file + `alembic upgrade --sql`) and follows these rules:
1. Start with `SET LOCAL lock_timeout = '3s'`: fail fast instead of queueing.
2. New foreign keys / CHECKs: add `NOT VALID`, then `VALIDATE CONSTRAINT` in a separate transaction (`autocommit_block`).
3. Indexes on existing tables: `CREATE INDEX CONCURRENTLY` (outside a transaction).
4. Big changes use **expand → migrate → contract**: add nullable column → backfill in small batches → validate → tighten (NOT NULL via a validated CHECK) → remove the old shape after the code no longer uses it.
5. Renames are never drop + add (data loss); use `rename_column`, or expand/contract when running code depends on the old name.
6. Every migration must pass upgrade → downgrade → upgrade and `alembic check`.

## Consequences
- More steps per change, and some changes span several deploys.
- No maintenance windows needed for schema changes.

## Sources
- PostgreSQL docs: ALTER TABLE (lock levels, NOT VALID, VALIDATE CONSTRAINT), CREATE INDEX CONCURRENTLY.
- Alembic docs: autocommit_block, offline (`--sql`) mode.
- First use: `migrations/versions/c11a4a824c56_explicit_fk_delete_rules.py`.
