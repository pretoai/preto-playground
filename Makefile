.PHONY: setup migrate admin serve setup-workspaces load-personas load-phase2-personas sync-phase2-personas run estimate verify load-guardrail-persona load-comparison-persona load-querysafe load-hiringcube patch-phase2-personas seed-forecasts verify-guardrails verify-forecasts verify-all-phase2 test lint format clean

PYTHON = uv run python

setup:
	uv sync --all-extras

migrate:
	$(PYTHON) manage.py migrate

admin:
	$(PYTHON) manage.py createsuperuser

serve:
	$(PYTHON) manage.py runserver 8001

setup-workspaces:
	$(PYTHON) scripts/setup_workspaces.py

load-personas:
	$(PYTHON) manage.py load_personas $(if $(RESET),--reset) $(if $(DRY_RUN),--dry-run) $(if $(PERSONA),--persona $(PERSONA))

sync-phase2-personas:
	$(PYTHON) manage.py sync_phase2_personas $(if $(DRY_RUN),--dry-run) $(if $(PERSONA),--persona $(PERSONA)) $(if $(SOURCE),--source $(SOURCE))

run:
	@if [ -z "$(RUN_ID)" ]; then \
		echo "Error: RUN_ID is required. Usage: make run RUN_ID=<id>"; \
		exit 1; \
	fi
	$(PYTHON) manage.py run_simulation $(RUN_ID)

estimate:
	@if [ -z "$(PERSONA_SLUG)" ]; then \
		echo "Error: PERSONA_SLUG is required. Usage: make estimate PERSONA_SLUG=<slug>"; \
		exit 1; \
	fi
	$(PYTHON) manage.py estimate_cost $(PERSONA_SLUG) $(if $(DAYS),--days $(DAYS))

verify:
	@if [ -z "$(RUN_ID)" ]; then \
		echo "Error: RUN_ID is required. Usage: make verify RUN_ID=<id>"; \
		exit 1; \
	fi
	$(PYTHON) manage.py verify_recommendations $(RUN_ID)

load-phase2-personas:
	$(PYTHON) manage.py load_phase2_personas $(if $(RESET),--reset) $(if $(PERSONA),--persona $(PERSONA))

load-guardrail-persona:
	$(PYTHON) manage.py load_guardrail_persona $(if $(RESET),--reset)

load-comparison-persona:
	$(PYTHON) manage.py load_comparison_persona $(if $(RESET),--reset)

load-querysafe:
	$(PYTHON) manage.py load_querysafe_persona $(if $(RESET),--reset)

load-hiringcube:
	$(PYTHON) manage.py load_hiringcube_persona $(if $(RESET),--reset)

patch-phase2-personas:
	$(PYTHON) manage.py patch_phase2_personas $(if $(DRY_RUN),--dry-run) $(if $(PERSONA),--persona $(PERSONA))

seed-forecasts:
	@if [ -z "$(PERSONA_SLUG)" ]; then \
		echo "Error: PERSONA_SLUG is required. Usage: make seed-forecasts PERSONA_SLUG=<slug>"; \
		exit 1; \
	fi
	$(PYTHON) manage.py seed_forecast_data $(PERSONA_SLUG) \
		$(if $(WEEKS),--weeks $(WEEKS)) \
		$(if $(GROWTH_RATE),--growth-rate $(GROWTH_RATE)) \
		$(if $(SPIKE_DAYS),--spike-days $(SPIKE_DAYS)) \
		$(if $(SPIKE_MULT),--spike-multiplier $(SPIKE_MULT)) \
		--yes

verify-guardrails:
	@if [ -z "$(RUN_ID)" ]; then \
		echo "Error: RUN_ID is required. Usage: make verify-guardrails RUN_ID=<id>"; \
		exit 1; \
	fi
	$(PYTHON) manage.py verify_guardrails $(RUN_ID) $(if $(ENFORCE),--enforce-mode)

verify-forecasts:
	@if [ -z "$(PERSONA_SLUG)" ]; then \
		echo "Error: PERSONA_SLUG is required. Usage: make verify-forecasts PERSONA_SLUG=<slug>"; \
		exit 1; \
	fi
	$(PYTHON) manage.py verify_forecasts $(PERSONA_SLUG)

verify-all-phase2:
	@echo "=== Phase 2 Verification ==="
	@if [ -z "$(GUARDA_RUN_ID)" ]; then echo "Warning: GUARDA_RUN_ID not set, skipping guardrail check"; else $(PYTHON) manage.py verify_guardrails $(GUARDA_RUN_ID); fi
	$(PYTHON) manage.py verify_forecasts sam-chatbuddy
	@if [ -n "$(KAI_RUN_ID)" ]; then $(PYTHON) manage.py verify_recommendations $(KAI_RUN_ID); fi
	@if [ -n "$(JORDAN_RUN_ID)" ]; then $(PYTHON) manage.py verify_recommendations $(JORDAN_RUN_ID); fi
	@if [ -n "$(SELA_RUN_ID)" ]; then $(PYTHON) manage.py verify_recommendations $(SELA_RUN_ID); fi
	@if [ -n "$(ZARA_RUN_ID)" ]; then $(PYTHON) manage.py verify_recommendations $(ZARA_RUN_ID); fi
	@if [ -n "$(REX_RUN_ID)" ]; then $(PYTHON) manage.py verify_recommendations $(REX_RUN_ID); fi
	@echo "=== Phase 2 verification complete ==="

test:
	uv run pytest -v

lint:
	uv run ruff check .
	uv run mypy .

format:
	uv run ruff format .

clean:
	find . -type d -name "__pycache__" -exec rm -rf {} + 2>/dev/null || true
	find . -type f -name "*.pyc" -delete 2>/dev/null || true
