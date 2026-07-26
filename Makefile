.PHONY: install test coverage benchmark demo build verify doctor server clean

install:
	python3 -m pip install -e '.[dev]'

test:
	PYTHONPATH=src python3 -m unittest discover -s tests -v

coverage:
	PYTHONPATH=src python3 -m coverage run --source=agent_forensics -m unittest discover -s tests
	python3 -m coverage report --fail-under=75

benchmark:
	PYTHONPATH=src python3 -m agent_forensics.cli benchmark --cases benchmarks/cases.json --output benchmark-results --trials 3 --workers 4

demo:
	@mkdir -p examples/.af/traces
	-af record --name poisoned-context-demo --cwd examples --store examples/.af/traces --diagnosis-config examples/diagnosis.json -- python3 demo_agent.py

doctor:
	PYTHONPATH=src python3 -m agent_forensics.cli doctor

server:
	PYTHONPATH=src python3 -m agent_forensics.cli server --store .af/traces

build:
	rm -rf dist build
	python3 -m pip wheel . -w dist --no-deps --no-build-isolation

verify:
	./scripts/verify_release.sh

clean:
	rm -rf build dist *.egg-info src/*.egg-info .af benchmark-results examples/.af .coverage htmlcov
	find . -type d -name __pycache__ -prune -exec rm -rf {} +
