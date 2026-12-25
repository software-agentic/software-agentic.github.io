---
name: sqlite-schema-change-core
description: Safely and idempotently add a column to an existing SQLite application, stopping for review on conflicting schema states and preserving existing data.
---

# SQLite schema change core, candidate version 2

Use this skill when a software change adds a column to an existing SQLite table.

1. Update the ORM model and every affected form, service, import path, and test, using application and database defaults valid for existing rows.
2. Inspect `PRAGMA table_info(<table>)` before emitting migration SQL.
3. If the column is absent, add it and verify row preservation.
4. If the requested column and definition already exist, return a no-op instead of executing the migration again.
5. If a column with the same name has a conflicting type, nullability, or default, stop and request human review. Do not guess or overwrite data.
6. Run the same migration twice in a file-backed test database, then run the full application regression suite.

Keep the schema check, migration, and verification in one auditable code path. Never delete or rebuild a production table merely to add one column.
