.PHONY: dev down test migrate lint build help

# Default target
help: ## Show this help
	@grep -E '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) | awk 'BEGIN {FS = ":.*?## "}; {printf "  \033[36m%-15s\033[0m %s\n", $$1, $$2}'

dev: ## Start all services with Docker Compose
	cd infra/compose && docker compose up --build

dev-d: ## Start all services in detached mode
	cd infra/compose && docker compose up --build -d

down: ## Stop all services
	cd infra/compose && docker compose down

logs: ## View logs from all services
	cd infra/compose && docker compose logs -f

build: ## Build all service images
	cd infra/compose && docker compose build

test: ## Run API tests
	cd apps/api && uv run pytest -v

test-coverage: ## Run API tests with coverage
	cd apps/api && uv run pytest --cov=app --cov-report=term-missing -v

migrate: ## Run database migrations
	cd apps/api && uv run alembic upgrade head

migrate-new: ## Create a new migration (usage: make migrate-new MSG="description")
	cd apps/api && uv run alembic revision --autogenerate -m "$(MSG)"

lint: ## Run linters
	cd apps/api && uv run ruff check .
	cd apps/api && uv run ruff format --check .

fmt: ## Auto-format code
	cd apps/api && uv run ruff format .
	cd apps/api && uv run ruff check --fix .

install: ## Install Python dependencies locally
	cd apps/api && uv sync --all-extras

install-web: ## Install Node dependencies locally
	cd apps/web && pnpm install

clean: ## Remove containers, volumes, and build artifacts
	cd infra/compose && docker compose down -v --remove-orphans
	cd apps/api && rm -rf __pycache__ .pytest_cache .ruff_cache htmlcov .coverage
	cd apps/web && rm -rf node_modules .next
