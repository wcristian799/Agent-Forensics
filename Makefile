.PHONY: install test pytest coverage benchmark demo build verify runtime-smoke wheel-smoke doctor integrations server clean

install:
	python3 -m pip install -e '.[dev]'

test:
	PYTHONPATH=src python3 -m unittest discover -s tests -v

pytest:
	python3 -m pytest -q

coverage:
	PYTHONPATH=src python3 -m coverage run --source=agent_forensics -m pytest -q
	python3 -m coverage report --fail-under=75

benchmark:
	PYTHONPATH=src python3 -m agent_forensics.cli benchmark --cases benchmarks/cases.json --output benchmark-results --trials 3 --workers 4

demo:
	PYTHONPATH=src python3 -m agent_forensics.cli demo --output .af/demo --trials 3 --workers 4

doctor:
	PYTHONPATH=src python3 -m agent_forensics.cli doctor

integrations:
	PYTHONPATH=src python3 -m agent_forensics.cli integrations status

server:
	PYTHONPATH=src python3 -m agent_forensics.cli server --store .af/traces

build:
	rm -rf dist build
	python3 -m pip wheel . -w dist --no-deps --no-build-isolation

verify:
	./scripts/verify_release.sh

runtime-smoke:
	./scripts/runtime_smoke.sh

wheel-smoke: build
	./scripts/wheel_smoke.sh

clean:
	rm -rf build dist *.egg-info src/*.egg-info .af benchmark-results examples/.af .coverage htmlcov .pytest_cache
	find . -type d -name __pycache__ -prune -exec rm -rf {} +
