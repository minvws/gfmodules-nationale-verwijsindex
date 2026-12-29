NEW_UID ?= $(shell id -u)
NEW_GID ?= $(shell id -g)
export NEW_UID NEW_GID
unexport VIRTUAL_ENV

SERVICE ?= nvi-shared nvi crypto-service beheer-api
RUNTIME = $(filter-out nvi-shared,$(SERVICE))
directory = $(if $(filter nvi-shared,$1),libs,services)/$1
run = cd $(call directory,$1) && poetry run

.PHONY: help install container-build up bash lint lint-fix type-check safety-check spelling-check spelling-fix test check fix

help: ## Display available commands
	@echo "Add SERVICE=<name> to limit a command to one of: nvi-shared nvi crypto-service beheer-api"
	@echo
	@grep -E '^[a-z-]+:.*?## .*$$' $(MAKEFILE_LIST) | awk 'BEGIN {FS = ":.*?## "}; {printf "\033[36m  %-20s\033[0m %s\n", $$1, $$2}'

install: $(SERVICE:%=install-%) ## Install the dependencies
install-%:
	cd $(call directory,$*) && poetry install --no-root $(if $(filter nvi-shared,$*),--all-extras)

container-build: ## Build the containers
	docker compose build $(RUNTIME)

up: ## Start the containers
	docker compose up $(if $(filter file,$(origin SERVICE)),,$(RUNTIME))

bash: ## Open a shell in a container, requires SERVICE
	docker compose run --rm $(RUNTIME) bash

lint: $(SERVICE:%=lint-%) ## Check for linting errors
lint-%:
	$(call run,$*) ruff check
	$(call run,$*) ruff format --diff

lint-fix: $(SERVICE:%=fix-lint-%) ## Fix linting errors
fix-lint-%:
	$(call run,$*) ruff check --fix --show-fixes
	$(call run,$*) ruff format

type-check: $(SERVICE:%=type-check-%) ## Check for typing errors
type-check-%:
	$(call run,$*) mypy --config-file ../../mypy.ini .

safety-check: $(SERVICE:%=safety-check-%) ## Check for security vulnerabilities
safety-check-%:
	$(call run,$*) pip-audit --skip-editable

spelling-check: $(SERVICE:%=spelling-check-%) ## Check spelling mistakes
spelling-check-%:
	$(call run,$*) codespell --config ../../.codespellrc . ../../docs

spelling-fix: $(SERVICE:%=spelling-fix-%) ## Fix spelling mistakes
spelling-fix-%:
	$(call run,$*) codespell --config ../../.codespellrc . ../../docs --write-changes --interactive=3

test: $(SERVICE:%=test-%) ## Run the automated tests
test-%:
	$(call run,$*) pytest -c ../../pytest.ini --rootdir=. tests --cov=. --cov-config=../../.coveragerc --cov-report=term --cov-report=xml

check: lint type-check safety-check spelling-check test ## Run all checks
fix: lint-fix spelling-fix ## Run all fixers
