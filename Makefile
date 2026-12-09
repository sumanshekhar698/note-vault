.PHONY: help install sync dev run upgrade downgrade revision current history heads secret lint format lint-fix sql-lint sql-fix purge-trash

# Usage: make <target>
#        make revision m="added bio column"

# hello.txt:
# 	echo "Hello" > hello.txt

help:
	@echo Common NoteVault commands:
	@echo   make install     Install deps with uv
	@echo   make sync        Sync lockfile deps
	@echo   make dev         Run FastAPI with reload
	@echo   make run         Run FastAPI (no reload)
	@echo   make upgrade     Apply migrations to head
	@echo   make downgrade   Roll back one migration
	@echo   make revision m="msg"  Autogenerate migration
	@echo   make current     Show current DB revision
	@echo   make history     Show migration history
	@echo   make heads       Show migration heads
	@echo   make secret      Generate a JWT secret
	@echo   make lint        Lint Python with Ruff
	@echo   make format      Format Python with Ruff
	@echo   make lint-fix   Auto-fix lint issues with Ruff
	@echo   make sql-lint    Lint SQL under sql/ with SQLFluff
	@echo   make sql-fix   Auto-format SQL under sql/ with SQLFluff
	@echo   make purge-trash Purge trash older than 30 days (all users)

install:
	uv sync

sync: install

dev:
	uv run fastapi dev app/main.py

run:
	uv run fastapi run app/main.py

upgrade:
	uv run alembic upgrade head

downgrade:
	uv run alembic downgrade -1

revision:
ifndef m
	$(error Usage: make revision m="your message")
endif
	uv run alembic revision --autogenerate -m "$(m)"

current:
	uv run alembic current

history:
	uv run alembic history

heads:
	uv run alembic heads

secret:
	uv run python -c "import secrets; print(secrets.token_urlsafe(64))"

lint:
	uv run ruff check .

format:
	uv run ruff format .

lint-fix:
	uv run ruff check --fix .

sql-lint:
	uv run sqlfluff lint sql/

sql-fix:
	uv run sqlfluff fix sql/ --force

purge-trash:
	uv run python scripts/purge_expired_trash.py
