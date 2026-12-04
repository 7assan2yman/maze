PYTHON ?= python3

.PHONY: run test

run:
	$(PYTHON) -m maze

test:
	$(PYTHON) -m unittest discover -s tests -v
