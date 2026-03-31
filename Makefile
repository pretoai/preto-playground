.PHONY: setup migrate admin serve setup-workspaces load-personas sync-phase2-personas run estimate verify test lint format clean

setup:
	uv sync --all-extras

migrate:
	python manage.py migrate

admin:
	python manage.py createsuperuser

serve:
	python manage.py runserver 8001

setup-workspaces:
	python scripts/setup_workspaces.py

load-personas:
	python manage.py load_personas $(if $(RESET),--reset) $(if $(DRY_RUN),--dry-run) $(if $(PERSONA),--persona $(PERSONA))

sync-phase2-personas:
	python manage.py sync_phase2_personas $(if $(DRY_RUN),--dry-run) $(if $(PERSONA),--persona $(PERSONA)) $(if $(SOURCE),--source $(SOURCE))

run:
	@if [ -z "$(RUN_ID)" ]; then \
		echo "Error: RUN_ID is required. Usage: make run RUN_ID=<id>"; \
		exit 1; \
	fi
	python manage.py run_simulation $(RUN_ID)

estimate:
	@if [ -z "$(PERSONA_SLUG)" ]; then \
		echo "Error: PERSONA_SLUG is required. Usage: make estimate PERSONA_SLUG=<slug>"; \
		exit 1; \
	fi
	python manage.py estimate_cost $(PERSONA_SLUG) $(if $(DAYS),--days $(DAYS))

verify:
	@if [ -z "$(RUN_ID)" ]; then \
		echo "Error: RUN_ID is required. Usage: make verify RUN_ID=<id>"; \
		exit 1; \
	fi
	python manage.py verify_recommendations $(RUN_ID)

test:
	pytest -v

lint:
	ruff check .
	mypy .

format:
	ruff format .

clean:
	find . -type d -name "__pycache__" -exec rm -rf {} + 2>/dev/null || true
	find . -type f -name "*.pyc" -delete 2>/dev/null || true
