.PHONY: test setup clean

VENV := .venv
PYTEST := $(VENV)/bin/pytest

setup:
	python3 -m venv $(VENV)
	$(VENV)/bin/pip install pytest

test:
	$(PYTEST) -q

clean:
	find . -type d -name __pycache__ -exec rm -rf {} +
	find . -type f -name '*.pyc' -delete


