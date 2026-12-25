---
name: sqlite-schema-change-core
description: Add a column to an existing SQLite-backed application while preserving existing rows and validating the migration with tests.
---

# SQLite schema change core, version 1

Use this skill when a software change adds a column to an existing SQLite table.

1. Inspect the ORM model, forms, service layer, import paths, and tests affected by the new field.
2. Add the field to the ORM model with an application default and a database default valid for existing rows.
3. Add an `ALTER TABLE ... ADD COLUMN` migration for databases created by an earlier application version, and call it after the ORM creates missing tables.
4. Preserve every existing row and verify the new value after migration.
5. Run the migration test and the complete application regression suite.

Do not delete or rebuild a production table merely to add one column.
