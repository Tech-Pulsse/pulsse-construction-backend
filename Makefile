PY := .venv/bin/python

.PHONY: help venv install install-dev run migrate makemigrations seed superuser test lint check-style fix-style schema shell clean

help:
	@echo "venv          Create .venv"
	@echo "install       Install packages"
	@echo "install-dev   Install packages + lint tools"
	@echo "run           Start the API on :8000"
	@echo "migrate       Apply migrations"
	@echo "makemigrations  Create migrations"
	@echo "seed          Load permissions and default roles"
	@echo "superuser     Create an admin user"
	@echo "test          Run all tests"
	@echo "lint          flake8"
	@echo "check-style   isort check"
	@echo "fix-style     isort fix"
	@echo "schema        Check the API docs build with no warnings"
	@echo "shell         Django shell"
	@echo "clean         Delete __pycache__"

venv:
	python3 -m venv .venv

install:
	$(PY) -m pip install -r requirements.txt

install-dev:
	$(PY) -m pip install -r requirements-dev.txt

run:
	$(PY) manage.py runserver 8000

migrate:
	$(PY) manage.py migrate

makemigrations:
	$(PY) manage.py makemigrations

seed:
	$(PY) manage.py seed_roles

superuser:
	$(PY) manage.py createsuperuser

test:
	$(PY) manage.py test apps core

lint:
	$(PY) -m flake8 .

check-style:
	$(PY) -m isort --check-only --diff .

fix-style:
	$(PY) -m isort .

schema:
	$(PY) manage.py spectacular --validate --fail-on-warn --file /dev/null

shell:
	$(PY) manage.py shell

clean:
	find . -path ./.venv -prune -o -type d -name __pycache__ -exec rm -rf {} +
