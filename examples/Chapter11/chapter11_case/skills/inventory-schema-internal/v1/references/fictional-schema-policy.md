# Fictional inventory schema policy

This file is invented for the Chapter 11 demonstration and contains no real organizational information.

- Supplier names are optional text and default to an empty string for legacy rows.
- Inventory master migrations must be idempotent.
- A conflicting existing column requires manual database-owner review.
