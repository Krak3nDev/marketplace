"""Database operations of a deploy, each a separate step (`marketplace <command>`, see main/cli.py and spec):

- `schema` — structural migrations (Alembic), blocking, run by the container on every start;
- `data_updates` — data backfills in small batches, non-blocking, run separately after the deploy;
- `indexes` — `CREATE INDEX CONCURRENTLY`, run separately (it may take long on a big table);
- `seed` — reference data for a fresh database, run once by hand.
"""
