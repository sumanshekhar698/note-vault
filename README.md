# 📝 NoteVault

Personal notes API built with **FastAPI**, **SQLAlchemy 2**, **Alembic**, and **MySQL**.

Users register/login with JWT (Bearer tokens), then create and manage their own notes. Tags exist in the database schema (many-to-many with notes); tag HTTP endpoints are a later phase.

| | |
|---|---|
| 📖 **API docs (Swagger)** | http://127.0.0.1:8000/docs |
| 📘 **ReDoc** | http://127.0.0.1:8000/redoc |
| 🔌 **Default port** | `8000` |
| 🐍 **Python** | `>= 3.14` (see `pyproject.toml`) |
| ⚡ **Package manager** | [uv](https://docs.astral.sh/uv/) |

---

## 📚 Table of contents

1. [✨ Features](#-features)
2. [🗺️ Project phases](#️-project-phases)
3. [🏗️ Architecture](#️-architecture)
4. [🗄️ Database schema](#️-database-schema)
5. [🌐 API overview](#-api-overview)
6. [🗑️ Soft delete (trash)](#️-soft-delete-trash)
7. [🧰 Prerequisites](#-prerequisites)
8. [⚡ Install uv](#-install-uv)
9. [🐬 Install MySQL](#-install-mysql)
10. [🚀 Project setup](#-project-setup)
11. [▶️ Running the app](#️-running-the-app)
12. [🔄 Migrations (Alembic)](#-migrations-alembic)
13. [🧪 Usage / try the API](#-usage--try-the-api)
14. [🛠️ Makefile shortcuts](#️-makefile-shortcuts)
15. [🔐 Auth flow](#-auth-flow-how-security-works)
16. [📁 Project layout](#-project-layout)
17. [🔑 Environment variables](#-environment-variables)
18. [🩹 Troubleshooting](#-troubleshooting)
19. [📄 License / notes](#-license--notes)

---

## ✨ Features

- 👤 User **register** / **login** (OAuth2 password form → JWT)
- 🔒 Password hashing with **Argon2** (`pwdlib`)
- 🎫 JWT access tokens (**HS256**, configurable expiry)
- 🗒️ Notes **CRUD** scoped to the authenticated user (IDOR-safe ownership checks)
- 🗑️ Notes **soft delete** (trash → restore or permanent delete)
- ❤️ Health endpoints for app + database
- 🔄 Schema changes via **Alembic** migrations
- ⚙️ Settings via `.env` + `pydantic-settings`

---

## 🗺️ Project phases

Build order used for this project (and a sensible learning path):

| Phase | Name | What you build | Status |
|------:|------|----------------|--------|
| **0** | Bootstrap | `uv` project, FastAPI app, `/`, `/health` | ✅ Done |
| **1** | Config & DB | `.env`, `Settings`, SQLAlchemy engine, `/health/db` | ✅ Done |
| **2** | Models | SQLAlchemy models: `User`, `Note`, `Tag`, `note_tags` | ✅ Done |
| **3** | Migrations | Alembic setup; create tables; later columns (e.g. `users.bio`) | ✅ Done |
| **4** | Notes API | Routers + services for note CRUD (temporary “dev user” auth) | ✅ Done |
| **5** | Auth API | Register, login, password hash, JWT create/decode | ✅ Done |
| **6** | Secure routes | Replace temp user with `OAuth2PasswordBearer` + `CurrentUser` | ✅ Done |
| **7** | Soft delete | `deleted_at`, trash / restore / permanent delete | ✅ Done |
| **8** | Tags API | CRUD tags; attach/detach tags on notes | 🧭 Planned |
| **9** | Hardening | Refresh tokens, rate limits, tests, Docker, CI | 🧭 Planned |

### 📌 Phase notes

- **Phase 4 → 6:** Early notes routes used a hardcoded dev user (`deps_old.py`). Production path is JWT in `app/core/deps.py`.
- **Phase 7:** Soft delete lives in `note_service` + notes router; see [Soft delete (trash)](#️-soft-delete-trash).
- **Phase 8:** Tables for tags already exist; HTTP surface is not wired yet.
- Keep phases incremental: schema → migrate → API → auth → secure.

---

## 🏗️ Architecture

### 🔀 High-level request flow

```text
Client (Insomnia / Swagger / curl)
        │
        ▼
┌───────────────────┐
│  FastAPI routers  │  auth / users / notes
│  (HTTP layer)     │
└─────────┬─────────┘
          │ Depends: SessionDep, CurrentUser
          ▼
┌───────────────────┐
│  Services         │  business logic
│  user_service     │  register, authenticate
│  note_service     │  CRUD + ownership
└─────────┬─────────┘
          │
          ▼
┌───────────────────┐
│  SQLAlchemy ORM   │  models ↔ MySQL
└─────────┬─────────┘
          │
          ▼
       MySQL DB
```

### 🧱 Layer responsibilities

| Layer | Location | Responsibility |
|-------|----------|----------------|
| **Entry** | `app/main.py` | Create `FastAPI` app, mount routers, health routes |
| **Routers** | `app/routers/` | HTTP paths, status codes, `response_model`, call services |
| **Schemas** | `app/schemas/` | Pydantic request/response validation (API boundary) |
| **Services** | `app/services/` | Business rules, DB queries, ownership checks |
| **Models** | `app/models/` | SQLAlchemy table mappings |
| **Core** | `app/core/` | Security (hash/JWT) + auth dependencies |
| **Config** | `app/config.py` | Env-backed settings |
| **DB** | `app/database.py` | Engine, session, `Base` |
| **Migrations** | `alembic/` | Versioned schema changes |

### 🔐 Auth dependency chain (protected routes)

```text
Authorization: Bearer <jwt>
        │
        ▼
OAuth2PasswordBearer (oauth2_scheme)
        │  extracts token string
        ▼
get_current_user()
        │  decode JWT → user_id → load User
        ▼
CurrentUser  →  injected into route handlers
```

Routes that declare `user: CurrentUser` are secured. Routes that do not (e.g. `/auth/register`, `/auth/login`, health) stay public.

---

## 🗄️ Database schema

### 📐 ER diagram

```text
┌──────────────┐         ┌──────────────┐         ┌──────────────┐
│    users     │         │    notes     │         │     tags     │
├──────────────┤         ├──────────────┤         ├──────────────┤
│ id PK        │◄──┐     │ id PK        │◄──┐     │ id PK        │
│ email UQ     │   │     │ title        │   │     │ name         │
│ name         │   │     │ content      │   │     │ user_id FK───┼──► users.id
│ hashed_pass  │   ├─────│ user_id FK───┼───┘     └──────────────┘
│ is_active    │   │     │ is_pinned    │                │
│ created_at   │   │     │ created_at   │                │
│ bio NULL     │   │     │ updated_at   │                │
│              │   │     │ deleted_at   │                │
└──────────────┘   │     └──────┬───────┘                │
                   │            │                        │
                   │            │     ┌────────────┐     │
                   │            └────►│ note_tags  │◄────┘
                   │                  ├────────────┤
                   │                  │ note_id PK/FK
                   │                  │ tag_id  PK/FK
                   │                  └────────────┘
                   │
                   └──── tags.user_id also references users.id
```

### 📋 Tables

#### `users`

| Column | Type | Notes |
|--------|------|--------|
| `id` | `INT` PK AI | Autoincrement |
| `email` | `VARCHAR(255)` | Unique + indexed; stored lowercased |
| `name` | `VARCHAR(100)` | |
| `hashed_password` | `VARCHAR(255)` | Argon2 hash; never returned in API |
| `is_active` | `BOOL` | Default `true` |
| `created_at` | `DATETIME` | Server default `now()` |
| `bio` | `VARCHAR(255)` NULL | Added in a later migration |

#### `notes`

| Column | Type | Notes |
|--------|------|--------|
| `id` | `INT` PK AI | |
| `title` | `VARCHAR(200)` | |
| `content` | `TEXT` | Default `""` |
| `is_pinned` | `BOOL` | Default `false` |
| `user_id` | `INT` FK → `users.id` | `ON DELETE CASCADE`, indexed |
| `created_at` | `DATETIME` | Server default |
| `updated_at` | `DATETIME` | Server default + `onupdate` |
| `deleted_at` | `DATETIME` NULL | Soft delete; `NULL` = active, indexed |

#### `tags`

| Column | Type | Notes |
|--------|------|--------|
| `id` | `INT` PK AI | |
| `name` | `VARCHAR(50)` | |
| `user_id` | `INT` FK → `users.id` | `ON DELETE CASCADE`, indexed |
| | | Unique `(user_id, name)` |

#### `note_tags` (association)

| Column | Type | Notes |
|--------|------|--------|
| `note_id` | `INT` PK/FK → `notes.id` | `ON DELETE CASCADE` |
| `tag_id` | `INT` PK/FK → `tags.id` | `ON DELETE CASCADE` |

### 📜 Migration history (current)

| Revision | Description |
|----------|-------------|
| `df971baaf195` | Create `users`, `notes`, `tags`, `note_tags` |
| `bc8511c07b3f` | Add `users.bio` |
| `a659add30aa7` | Add `notes.deleted_at` (+ index) |

---

## 🌐 API overview

| Method | Path | Auth | Description |
|--------|------|------|-------------|
| `GET` | `/` | Public | Welcome message |
| `GET` | `/health` | Public | App liveness |
| `GET` | `/health/db` | Public | DB connectivity + MySQL version |
| `POST` | `/auth/register` | Public | Create user (JSON) |
| `POST` | `/auth/login` | Public | Login (form: `username`=email, `password`) → JWT |
| `GET` | `/users/me` | Bearer | Current user profile |
| `GET` | `/notes` | Bearer | List own **active** notes |
| `POST` | `/notes` | Bearer | Create note |
| `GET` | `/notes/trash` | Bearer | List own trashed notes (includes `deleted_at`) |
| `DELETE` | `/notes/trash` | Bearer | Permanently delete all own trashed notes (`204`) |
| `DELETE` | `/notes/trash/expired` | Bearer | Purge own trash older than 30 days → `{"purged": N}` |
| `GET` | `/notes/{id}` | Bearer | Get own **active** note |
| `PATCH` | `/notes/{id}` | Bearer | Partial update (active only) |
| `DELETE` | `/notes/{id}` | Bearer | Soft-delete → trash (`204`) |
| `POST` | `/notes/{id}/restore` | Bearer | Restore from trash (`200`) |
| `DELETE` | `/notes/{id}/permanent` | Bearer | Hard-delete a trashed note (`204`) |

Interactive docs: **http://127.0.0.1:8000/docs**

---

## 🗑️ Soft delete (trash)

`DELETE /notes/{id}` no longer removes the row. It sets `deleted_at` (UTC). The note stays in the DB until restore or permanent delete.

### Design

| Piece | Choice |
|-------|--------|
| Column | `notes.deleted_at` nullable, **no default**, indexed (`NULL` = active) |
| Soft delete | `delete_note` sets `deleted_at = now(UTC)` |
| Active reads | `list` / `get` / `update` / soft-delete use `get_owned_note` (`deleted_at IS NULL`) |
| Trash reads | `get_owned_note_any` finds owned notes even when trashed (restore / permanent) |
| Schema | `NoteTrashRead` extends `NoteRead` with `deleted_at` |
| Route order | `GET`/`DELETE /notes/trash` (+ `/trash/expired`) registered **before** `/{note_id}` so `"trash"` is not parsed as an id |
| Ownership | Every query filters `user_id`; other users get `404` (including trash / restore / permanent) |
| Expired purge (user) | `DELETE /notes/trash/expired` hard-deletes **this user’s** trash older than **30 days** |
| Expired purge (cron) | `scripts/purge_expired_trash.py` hard-deletes **everyone’s** expired trash (same 30-day rule) |

Status codes that matter:

- Soft-delete when already trashed → **404**
- Restore an active note → **409**
- Permanent-delete an active note → **409**

Logic lives in `app/services/note_service.py`; routers stay thin.

### Relationship leak points

SQLAlchemy relationships do **not** apply the `deleted_at IS NULL` filter:

- `User.notes` — loading `user.notes` can include trashed notes
- `Tag.notes` — via `note_tags`, can include trashed notes

**How we handle it:** HTTP note endpoints never use those relationships for listing. They always go through `note_service` queries that filter explicitly. When a Tags API is added, tag↔note endpoints must reuse the same active/trash helpers (or a shared `primaryjoin`) so deleted notes do not leak.

### Cron / scheduled purge (all users)

Manual run:

```powershell
make purge-trash
# or
uv run python scripts/purge_expired_trash.py
uv run python scripts/purge_expired_trash.py --days 30
```

**Linux / macOS cron** (daily at 03:15, adjust the project path):

```cron
15 3 * * * cd /path/to/note-vault && uv run python scripts/purge_expired_trash.py >> /var/log/notevault-purge.log 2>&1
```

**Windows Task Scheduler:** create a daily task that runs:

```powershell
cd C:\Users\suman\Downloads\code\python\FAST_API\note-vault
uv run python scripts/purge_expired_trash.py
```

The HTTP endpoint stays for “purge my expired trash now”; the script is what you schedule for the whole database.

#### Scheduling options (explore later)

Today we use an **external** trigger (OS cron / Task Scheduler) calling `scripts/purge_expired_trash.py`. Other approaches we may try later:

| Approach | Idea | Pros | Watch-outs |
|----------|------|------|------------|
| **OS / host cron** (current) | Cron, Task Scheduler, K8s CronJob, host “scheduled job” | Simple; works even if API workers restart; no extra deps | Must deploy/ops the schedule separately |
| **APScheduler** | Schedule inside the FastAPI process on startup | Easy in a single-process app | Multiple workers can run the job **twice** unless you add locking |
| **FastAPI lifespan + `asyncio`** | DIY sleep loop in app lifespan | No third-party lib | Weak for production; same multi-worker issue |
| **Celery Beat / ARQ / RQ** | Job queue + beat/scheduler | Solid for production | Needs Redis/broker and more ops |

**Rule of thumb:** learning / one process → script+cron or APScheduler is fine; multiple API replicas → prefer **external cron** (or a real beat/queue), not “schedule inside every FastAPI worker.”

---

## 🧰 Prerequisites

| Tool | Recommended | Why |
|------|-------------|-----|
| **Python** | **3.14+** | Required by `requires-python` in `pyproject.toml` |
| **uv** | Latest | Install deps, run app, lockfile |
| **MySQL** | **8.0.x or 8.4 LTS** | App database ([MySQL 8.4 is Innovation/LTS track](https://dev.mysql.com/doc/relnotes/mysql/8.4/en/); **8.0** is widely supported and fine) |
| **make** (optional) | GNU Make | Shortcuts in `Makefile` |
| **Git** | Any recent | Version control |

**MySQL recommendation for this project:** use **MySQL 8.0** (stable, everywhere) or **8.4 LTS** if you want the current LTS line. Avoid MySQL 5.7 (EOL). MariaDB 10.11+ often works with SQLAlchemy/PyMySQL but this project is documented against **MySQL**.

Also useful: Insomnia / Postman / curl for API calls.

---

## ⚡ Install uv

`uv` is a fast Python package/project manager.

### 🪟 Windows (PowerShell)

```powershell
powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"
```

Close and reopen the terminal, then verify:

```powershell
uv --version
```

### 🍎 macOS / Linux

```bash
curl -LsSf https://astral.sh/uv/install.sh | sh
uv --version
```

Docs: https://docs.astral.sh/uv/getting-started/installation/

---

## 🐬 Install MySQL

### 🪟 Windows

1. Download **MySQL Installer** for Windows from https://dev.mysql.com/downloads/installer/
2. Install **MySQL Server 8.0** or **8.4**
3. Set a root password; keep the server running as a Windows service
4. Optional GUI: MySQL Workbench

### 🍎 macOS (Homebrew)

```bash
brew install mysql@8.0
brew services start mysql@8.0
mysql_secure_installation
```

### 🐧 Linux (Ubuntu/Debian example — MySQL 8.0)

```bash
sudo apt update
sudo apt install mysql-server
sudo systemctl enable --now mysql
sudo mysql_secure_installation
```

### 🆕 Create database and user

In the MySQL client (`mysql -u root -p`):

```sql
CREATE DATABASE notevault CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;

CREATE USER 'notevault'@'localhost' IDENTIFIED BY 'notevault_pass';
GRANT ALL PRIVILEGES ON notevault.* TO 'notevault'@'localhost';
FLUSH PRIVILEGES;
```

Match these values in your `.env` `DATABASE_URL` (see below).

Verify:

```sql
SHOW DATABASES;
SELECT VERSION();
```

---

## 🚀 Project setup

From the `note-vault` directory:

### 1️⃣ Clone / enter project

```powershell
cd path\to\note-vault
```

### 2️⃣ Install Python dependencies with uv

```powershell
uv sync
```

This creates `.venv` and installs everything from `pyproject.toml` / `uv.lock`.

### 3️⃣ Configure environment

```powershell
copy .env.example .env
```

Edit `.env`:

```env
APP_NAME=NoteVault
DEBUG=true
DATABASE_URL=mysql+pymysql://notevault:notevault_pass@localhost:3306/notevault

JWT_SECRET=replace-with-a-long-random-string
JWT_ALGORITHM=HS256
ACCESS_TOKEN_EXPIRE_MINUTES=30
```

Generate a strong JWT secret:

```powershell
uv run python -c "import secrets; print(secrets.token_urlsafe(64))"
```

Paste the output into `JWT_SECRET`. **Never commit real secrets.**

### 4️⃣ Apply database migrations

```powershell
uv run alembic upgrade head
```

Or: `make upgrade` (if Make is installed).

### 5️⃣ Confirm DB health (after starting the server)

`GET http://127.0.0.1:8000/health/db` → `{"database":"ok","mysql_version":"..."}`

---

## ▶️ Running the app

### 💻 Development (auto-reload)

```powershell
uv run fastapi dev app/main.py
```

### 🚢 Production-style (no reload)

```powershell
uv run fastapi run app/main.py
```

Or via Make:

```powershell
make dev
make run
```

Then open:

- App: http://127.0.0.1:8000  
- Swagger: http://127.0.0.1:8000/docs  

---

## 🔄 Migrations (Alembic)

| Task | Command |
|------|---------|
| Apply all | `uv run alembic upgrade head` |
| Roll back one | `uv run alembic downgrade -1` |
| Current revision | `uv run alembic current` |
| History | `uv run alembic history` |
| Autogenerate | `uv run alembic revision --autogenerate -m "message"` |

Typical change workflow:

1. Edit SQLAlchemy models under `app/models/`
2. `uv run alembic revision --autogenerate -m "describe change"`
3. Review the new file under `alembic/versions/`
4. `uv run alembic upgrade head`

`alembic/env.py` loads models and uses `DATABASE_URL` from settings (not only `alembic.ini`).

### ⚠️ If you see `Can't locate revision identified by '...'`

The DB `alembic_version` table points at a revision file that is missing locally. Fix by restoring the missing migration, or (dev only) aligning/stamping carefully after you understand the DB state:

```powershell
uv run alembic history
uv run alembic stamp head
```

Use `stamp` only when the schema already matches and you intentionally skip running SQL.

---

## 🧪 Usage / try the API

### 🅰️ Swagger UI

1. Start the server  
2. Open http://127.0.0.1:8000/docs  
3. `POST /auth/register` with JSON  
4. `POST /auth/login` — use form fields; **username** = email  
5. Click **Authorize**, paste `access_token`  
6. Call `/users/me` and `/notes`

### 🅱️ PowerShell examples

**Register (JSON):**

```powershell
Invoke-RestMethod -Method Post -Uri "http://127.0.0.1:8000/auth/register" `
  -ContentType "application/json" `
  -Body '{"email":"you@example.com","name":"You","password":"secret123"}'
```

**Login (form-urlencoded — not JSON):**

```powershell
Invoke-RestMethod -Method Post -Uri "http://127.0.0.1:8000/auth/login" `
  -ContentType "application/x-www-form-urlencoded" `
  -Body @{ username = "you@example.com"; password = "secret123" }
```

**Create a note (Bearer token):**

```powershell
$token = "PASTE_ACCESS_TOKEN"
Invoke-RestMethod -Method Post -Uri "http://127.0.0.1:8000/notes" `
  -Headers @{ Authorization = "Bearer $token" } `
  -ContentType "application/json" `
  -Body '{"title":"First note","content":"Hello","is_pinned":false}'
```

### 📥 Insomnia

An exported collection may be present (e.g. `Insomnia_*.yaml`). Import it in Insomnia:

1. Health checks — public  
2. Register — JSON body  
3. Login — **Form URL Encoded** (`username`, `password`)  
4. Notes / me — header `Authorization: Bearer <token>`

---

## 🛠️ Makefile shortcuts

Optional. Install GNU Make on Windows first (`winget install ezwinports.make`, Chocolatey, or Scoop).

| Target | Action |
|--------|--------|
| `make help` | List commands |
| `make install` | `uv sync` |
| `make dev` | Dev server |
| `make run` | Prod-style server |
| `make upgrade` | Migrations to head |
| `make downgrade` | One step back |
| `make revision m="msg"` | Autogenerate migration |
| `make current` / `history` / `heads` | Alembic info |
| `make secret` | Print a JWT secret |
| `make lint` | Lint Python with Ruff |
| `make format` | Format Python with Ruff |
| `make lint-fix` | Auto-fix Ruff lint issues |
| `make sql-lint` | Lint `sql/` with SQLFluff (MySQL) |
| `make sql-fix` | Auto-format `sql/` with SQLFluff |
| `make purge-trash` | Purge all users’ trash older than 30 days |

`make` is installed globally; each project’s local `Makefile` defines its targets.

### Ruff

Python lint and format for `app/` and `alembic/` (config in `pyproject.toml` under `[tool.ruff]`). Dev dependency via `uv` (`dependency-groups.dev`).

```powershell
uv sync
make lint
make format
make lint-fix
```

Or without Make:

```powershell
uv run ruff check .
uv run ruff format .
uv run ruff check --fix .
```

#### Black-compatible formatting

[`ruff format`](https://docs.astral.sh/ruff/formatter/) follows the style of **[Black](https://black.readthedocs.io/)**, the widely used opinionated Python formatter. You do **not** need Black installed — Ruff implements the same layout rules (faster, one tool with the linter).

Notable behaviors:

- If a statement fits within `line-length` (**120** here), the formatter may collapse a multi-line call into **one line**. That is intentional, not a bug.
- With `target-version = "py314"`, Ruff may also drop optional parentheses (e.g. `except A, B:` is valid on Python 3.14+).

| Setting | Value | Meaning |
|---------|--------|---------|
| `target-version` | `py314` | Match project Python |
| `line-length` | `120` | Soft wrap limit (Black-style); same as SQLFluff |
| Lint rules | `E`, `W`, `F`, `I`, `B`, `UP` | pycodestyle, Pyflakes, isort, bugbear, pyupgrade |
| Ignored | `UP037` | Keep quoted `Mapped["Model"]` forward refs |
| `extend-exclude` | `.venv`, `alembic/versions` | Skip venv and applied migration history |
| Format quotes | double | Prefer `"..."` |

### SQLFluff

Lint and format raw `.sql` scripts under `sql/` (e.g. `sql/create_database.sql`). Config lives in `.sqlfluff`. Dev dependency: `uv` (`dependency-groups.dev` in `pyproject.toml`).

```powershell
uv sync
make sql-lint
make sql-fix
```

Or without Make:

```powershell
uv run sqlfluff lint sql/
uv run sqlfluff fix sql/
```

#### `.sqlfluff` settings

| Setting | Value | Meaning |
|---------|--------|---------|
| `dialect` | `mysql` | Parse as MySQL |
| `templater` | `raw` | Plain SQL only (no Jinja) |
| `max_line_length` | `120` | Soft line-length limit |
| `sql_file_exts` | `.sql` | Only lint `.sql` files |
| `exclude_rules` | `ambiguous.column_count`, `structure.column_order` | Softer starter rules (re-enable later if you want) |
| Indentation | 4 spaces | `tab_space_size = 4`, `indent_unit = space` |
| Keywords | UPPER | e.g. `SELECT`, `FROM`, `WHERE` |
| Identifiers | lower | table/column names |
| Functions | UPPER | e.g. `COUNT`, `NOW` |
| Aliases | explicit `AS` | prefer `users AS u`, not `users u` |

#### `.sqlfluffignore`

Ignores `.venv/`, `__pycache__/`, and **`alembic/versions/`**. Alembic revisions are Python files with embedded SQL; do not auto-format applied migration history.

---

## 🔐 Auth flow (how security works)

1. **Register** — `UserCreate` JSON → hash password → store user → return `UserRead` (no password).  
2. **Login** — OAuth2 form (`username` + `password`) → verify hash → return `{ "access_token": "...", "token_type": "bearer" }`.  
3. **Protected route** — send `Authorization: Bearer <token>`.  
4. **`get_current_user`** — validate JWT, load user, reject inactive/missing.  
5. **Notes** — every query/filter checks `user_id` so users only see their own data.

🔓 Public: `/`, `/health`, `/health/db`, `/auth/*`  
🔒 Protected: `/users/me`, `/notes/*`

---

## 📁 Project layout

```text
note-vault/
├── app/
│   ├── main.py              # FastAPI app + health
│   ├── config.py            # Settings from .env
│   ├── database.py          # Engine, Session, Base
│   ├── core/
│   │   ├── security.py      # hash/verify password, JWT
│   │   └── deps.py          # OAuth2 + CurrentUser
│   ├── models/              # SQLAlchemy models
│   ├── schemas/             # Pydantic schemas
│   ├── routers/             # auth, users, notes
│   └── services/            # business logic
├── alembic/
│   ├── env.py
│   └── versions/            # migration scripts
├── sql/                     # raw .sql scripts (linted by SQLFluff)
│   ├── create_database.sql  # create DB + user
│   └── example_select_notes.sql
├── scripts/
│   └── purge_expired_trash.py  # cron: purge expired trash (all users)
├── alembic.ini
├── Makefile
├── pyproject.toml           # deps + [tool.ruff]
├── uv.lock
├── .sqlfluff                # SQLFluff style (MySQL)
├── .sqlfluffignore
├── .env.example
├── .env                     # local secrets (do not commit)
└── README.md
```

---

## 🔑 Environment variables

| Variable | Required | Description |
|----------|----------|-------------|
| `APP_NAME` | No | API title (default `NoteVault`) |
| `DEBUG` | No | SQL echo / debug (default `false`) |
| `DATABASE_URL` | **Yes** | `mysql+pymysql://USER:PASS@HOST:PORT/DB` |
| `JWT_SECRET` | **Yes** | Secret for signing tokens |
| `JWT_ALGORITHM` | No | Default `HS256` |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | No | Default `15` in code; set in `.env` (example uses `30`) |

URL shape:

```text
mysql+pymysql://username:password@localhost:3306/notevault
```

---

## 🩹 Troubleshooting

| Symptom | Likely cause | Fix |
|---------|----------------|-----|
| `Can't connect to MySQL` | Server down / wrong URL | Start MySQL; check user/password/db name |
| `1045 Access denied` | Bad credentials | Reset user grants; fix `.env` |
| `Can't locate revision ...` | DB version ≠ local files | Restore migration or stamp carefully |
| Login `422` | Sent JSON instead of form | Use form-urlencoded; field `username` = email |
| Notes `401` | Missing/invalid token | Login again; send `Authorization: Bearer ...` |
| Notes `404` | Wrong id or not owner | Use an id that belongs to the logged-in user |
| `ModuleNotFoundError` | Deps not installed | Run `uv sync` from `note-vault` |
| `make` not found | Make not installed | Install Make or use `uv run ...` directly |

---

## 📄 License / notes

💡 Learning / portfolio project. Treat `.env` and JWT secrets as private. Prefer strong `JWT_SECRET` values in any shared or deployed environment.
