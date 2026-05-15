PYTHON := $(if $(wildcard .venv/bin/python),.venv/bin/python,python3)

.PHONY: install run test

install:
	python3 -m venv .venv
	.venv/bin/python -m pip install -r requirements.txt

run:
	$(PYTHON) -m uvicorn app.main:app --reload

test:
	$(PYTHON) -m compileall app tests
	$(PYTHON) -m pytest -q
