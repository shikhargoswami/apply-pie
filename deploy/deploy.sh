#!/usr/bin/env bash
# Ship a committed version of the code to the hosted dev or prod site.
#   ./deploy/deploy.sh dev           # current commit  -> https://$DEV_DOMAIN  (test site, no daily emails)
#   ./deploy/deploy.sh prod          # tip of main     -> https://$PROD_DOMAIN (tagged vYYYY.MM.DD.HHMM)
#   ./deploy/deploy.sh prod v2026.11.03.1530         # roll back (or forward) to a release tag
#
# Gates: clean working tree; prod only from commits on main (pushed, if there is a remote);
# lint + tests run on the exact commit being shipped; health check after; automatic rollback on failure.
# Server data (accounts, history, companies) is never overwritten; prod's database is backed up first.
set -euo pipefail
cd "$(dirname "$0")/.."
ROOT=$(pwd)
# shellcheck source=hosts.env
source deploy/hosts.env

ENVIRONMENT="${1:?usage: deploy.sh dev|prod [git-ref]}"
case "$ENVIRONMENT" in
  dev)  SERVICE=app-dev; DOMAIN=$DEV_DOMAIN;  DATA=data-dev; DEFAULT_REF=HEAD ;;
  prod) SERVICE=app;     DOMAIN=$PROD_DOMAIN; DATA=data;     DEFAULT_REF=main ;;
  *) echo "usage: deploy.sh dev|prod [git-ref]"; exit 1 ;;
esac
REF="${2:-$DEFAULT_REF}"
SSH=(ssh -o StrictHostKeyChecking=accept-new "$SERVER")
COMPOSE="sudo docker compose --env-file stack.env"

die() { echo "✗ $*" >&2; exit 1; }
step() { echo "▶ $*"; }

# ------------------------------------------------------------------ gates
[ -z "$(git status --porcelain)" ] || die "Uncommitted changes. Commit or stash them first: only committed code is deployed."
SHA=$(git rev-parse --verify --quiet "$REF^{commit}") || die "Unknown git ref: $REF"
[ -f ".env.$ENVIRONMENT" ] || die "Missing .env.$ENVIRONMENT (copy .env.example and fill it in)."

NEW_TAG=""
if [ "$ENVIRONMENT" = prod ]; then
  git merge-base --is-ancestor "$SHA" main || die "Production only runs code that is on main. Merge it into main first."
  if git remote get-url origin >/dev/null 2>&1; then
    git fetch -q origin main --tags
    [ "$(git rev-parse main)" = "$(git rev-parse origin/main)" ] || die "Local main differs from origin/main. Push or pull first."
  fi
  VERSION=$(git describe --tags --exact-match --match 'v*' "$SHA" 2>/dev/null || true)
  if [ -z "$VERSION" ]; then
    VERSION="v$(date +%Y.%m.%d.%H%M)"
    NEW_TAG=$VERSION
  fi
else
  VERSION="$(git describe --tags --always "$SHA")@$(git rev-parse --abbrev-ref HEAD)"
fi

BUILD=$(mktemp -d)
trap 'rm -rf "$BUILD"' EXIT
git archive "$SHA" | tar -x -C "$BUILD"
echo "$VERSION" > "$BUILD/VERSION"

step "Lint + tests on $VERSION ($(git rev-parse --short "$SHA"))"
if [ -d "$BUILD/tests" ]; then
  (cd "$BUILD" && "$ROOT/.venv/bin/python" -m ruff check . && "$ROOT/.venv/bin/python" -m pytest -q -p no:cacheprovider) \
    || die "Checks failed; nothing was deployed."
else
  echo "  (this commit predates the test suite; skipping)"
fi

# ------------------------------------------------------------------ server
step "Preparing server"
"${SSH[@]}" 'bash -s' < deploy/setup-server.sh
"${SSH[@]}" 'bash -s' <<'EOF'
set -e
cd ~/jobagent
mkdir -p src data data-dev
# One-time move from the single-environment layout (code at the top level, secrets in .env).
if [ -d jobagent ]; then
  [ -f .env ] && [ ! -f .env.prod ] && mv .env .env.prod
  rm -rf jobagent config deploy Dockerfile README.md requirements.txt .compose.env .env.example .gitignore .vscode
fi
EOF
# Caddyfile is bind-mounted as a single file, which pins the inode the container started with: a replaced
# file (rsync's default) stays invisible inside it. So it is written --inplace, and the reload below
# feeds Caddy the server's current file directly rather than trusting the mount.
rsync -az --inplace -e "${SSH[*]:0:3}" deploy/stack/docker-compose.yml deploy/stack/Caddyfile "$SERVER:~/jobagent/"
printf 'PROD_DOMAIN=%s\nDEV_DOMAIN=%s\nLEGACY_PROD_DOMAIN=%s\nLEGACY_DEV_DOMAIN=%s\n' \
  "$PROD_DOMAIN" "$DEV_DOMAIN" "$LEGACY_PROD_DOMAIN" "$LEGACY_DEV_DOMAIN" | "${SSH[@]}" "cat > ~/jobagent/stack.env"
rsync -az -e "${SSH[*]:0:3}" ".env.$ENVIRONMENT" "$SERVER:~/jobagent/.env.$ENVIRONMENT"
"${SSH[@]}" "chmod 600 ~/jobagent/.env.*"   # macOS rsync has no --chmod

if [ "$ENVIRONMENT" = prod ]; then
  step "Backing up the production database"
  "${SSH[@]}" "sudo python3 - \$HOME/jobagent/$DATA pre-$VERSION" < deploy/backup_db.py
fi

step "Building and starting $SERVICE (this takes a few minutes on the Micro VM)"
"${SSH[@]}" "cd ~/jobagent && rm -rf src/$ENVIRONMENT.prev && { [ ! -d src/$ENVIRONMENT ] || mv src/$ENVIRONMENT src/$ENVIRONMENT.prev; }"
rsync -az --delete -e "${SSH[*]:0:3}" "$BUILD/" "$SERVER:~/jobagent/src/$ENVIRONMENT/"
"${SSH[@]}" "cd ~/jobagent && $COMPOSE up -d --build $SERVICE caddy && \
  $COMPOSE exec -T caddy sh -c 'cat > /tmp/Caddyfile && caddy reload --config /tmp/Caddyfile --adapter caddyfile' < Caddyfile && \
  sudo docker image prune -f >/dev/null && sudo docker builder prune -f --filter until=168h >/dev/null"

# ------------------------------------------------------------------ verify
step "Health check https://$DOMAIN/healthz (first deploy of a domain waits for its HTTPS certificate)"
healthy=""
for _ in $(seq 1 36); do
  if curl -fsS --max-time 10 "https://$DOMAIN/healthz" 2>/dev/null | grep -qF "\"version\":\"$VERSION\""; then
    healthy=1; break
  fi
  sleep 5
done

if [ -z "$healthy" ]; then
  if "${SSH[@]}" "[ -d ~/jobagent/src/$ENVIRONMENT.prev ]"; then
    step "Rolling back to the previous release"
    "${SSH[@]}" "cd ~/jobagent && rm -rf src/$ENVIRONMENT.failed && mv src/$ENVIRONMENT src/$ENVIRONMENT.failed && \
      mv src/$ENVIRONMENT.prev src/$ENVIRONMENT && $COMPOSE up -d --build $SERVICE"
    die "$VERSION failed its health check and was rolled back. See: make logs-$ENVIRONMENT"
  fi
  die "$VERSION failed its health check (no previous release to roll back to). See: make logs-$ENVIRONMENT"
fi

if [ -n "$NEW_TAG" ]; then
  git tag -a "$NEW_TAG" "$SHA" -m "Production release $NEW_TAG"
  git remote get-url origin >/dev/null 2>&1 && git push -q origin "$NEW_TAG"
  echo "  tagged $NEW_TAG (roll back later with: make rollback TAG=$NEW_TAG)"
fi
echo
echo "✓ $ENVIRONMENT is running $VERSION at https://$DOMAIN"
