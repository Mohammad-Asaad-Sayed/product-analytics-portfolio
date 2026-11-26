PYTHON ?= python3
VENV ?= .venv
PIP := $(VENV)/bin/pip
PY := $(VENV)/bin/python

.PHONY: setup all lakehouse validate test app streamlit clean

setup:
	$(PYTHON) -m venv $(VENV)
	$(PIP) install --upgrade pip
	$(PIP) install -r requirements.txt

all: lakehouse validate

lakehouse:
	$(PY) python/build_lakehouse.py

validate:
	$(PY) python/validate.py

test:
	$(PY) -m pytest tests -q

app: streamlit
streamlit:
	$(PY) -m streamlit run app.py

clean:
	rm -rf data/processed/*
