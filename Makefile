# Everyday commands. `make help` lists them.
include deploy/hosts.env
PY := .venv/bin/python
REMOTE := ssh $(SERVER) 'cd ~/jobagent && sudo docker compose --env-file stack.env

.PHONY: help install run test lint check deploy-dev deploy-prod rollback logs-dev logs-prod status backup access-report

help:            ## list commands
	@grep -E '^[a-z-]+:.*##' Makefile | sed 's/:.*## /\t/'

install:         ## create the venv, install deps + Chromium, enable git hooks
	python3 -m venv .venv
	$(PY) -m pip install -q -r requirements-dev.txt
	$(PY) -m playwright install chromium
	git config core.hooksPath .githooks

run:             ## run the site locally with auto-reload (http://localhost:8000)
	APP_ENV=local RUN_SCHEDULER=0 $(PY) -m uvicorn jobagent.web:app --reload --port 8000

test:            ## run the test suite
	$(PY) -m pytest

lint:            ## static checks
	$(PY) -m ruff check .

check: lint test ## everything CI runs

deploy-dev:      ## ship the current commit to the dev site
	./deploy/deploy.sh dev

deploy-prod:     ## ship main to production (tagged release)
	./deploy/deploy.sh prod

rollback:        ## redeploy an earlier release to production: make rollback TAG=v2026.11.03.1530
	@test -n "$(TAG)" || (echo "usage: make rollback TAG=<tag>  (tags: git tag -l 'v*')"; exit 1)
	./deploy/deploy.sh prod $(TAG)

logs-dev:        ## follow the dev site's logs
	$(REMOTE) logs -f --tail 200 app-dev'

logs-prod:       ## follow production's logs
	$(REMOTE) logs -f --tail 200 app'

status:          ## containers, health and versions on the server
	$(REMOTE) ps'
	@curl -fsS https://$(PROD_DOMAIN)/healthz; echo "  <- prod"
	@curl -fsS https://$(DEV_DOMAIN)/healthz; echo "  <- dev"

backup:          ## take a production database backup now
	ssh $(SERVER) 'sudo python3 - $$HOME/jobagent/data manual' < deploy/backup_db.py

access-report:   ## who is hitting a site, from the temporary web-server log: make access-report ENV=prod
	@test "$(ENV)" = prod -o "$(ENV)" = dev || (echo "usage: make access-report ENV=prod|dev"; exit 1)
	ssh $(SERVER) 'cd ~/jobagent && sudo docker compose --env-file stack.env exec -T caddy sh -c "cat /data/access-$(ENV)*.log 2>/dev/null"' | $(PY) deploy/access_report.py
