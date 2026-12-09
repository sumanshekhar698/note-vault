# SQL scripts

Put raw `.sql` files here (seeds, one-off fixes, reports).

## Bootstrap database

Create the MySQL database and app user (as root):

```powershell
mysql -u root -p < sql/create_database.sql
```

Default credentials match the README / local `.env` example (`notevault` / `notevault_pass`). Change the password for anything beyond local dev.

Lint / format with SQLFluff from the project root:

```powershell
make sql-lint
make sql-fix
```

Or:

```powershell
uv run sqlfluff lint sql/
uv run sqlfluff fix sql/
```

Alembic migrations stay under `alembic/versions/` (Python) and are ignored by SQLFluff.
