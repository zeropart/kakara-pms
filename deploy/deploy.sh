#!/usr/bin/env bash
# Deploy a new release of Kakara PMS on this server. Run from the repo root:  deploy/deploy.sh
#   as root with normal Docker, or as the docker user with rootless Docker (detected automatically).
# - first run: creates /opt/kakara-pms, generates .env (fresh keys, free port in 3500-3599), loads Medex data
# - copies the repo to /opt/kakara-pms/releases/<timestamp>, builds image kakara-pms:<timestamp>
# - runs the API tests in the new image first (abort on failure; the old release keeps running)
# - starts it, health-checks GET /api/health, switches the "current" symlink
# - on failure: restarts the previous release and exits non-zero
# Options (env vars, first run only): BIND_IP=0.0.0.0|127.0.0.1|<tailscale ip>  APP_PORT=3500
set -euo pipefail
SRC=$(cd "$(dirname "$0")/.." && pwd)
source "$SRC/deploy/lib.sh"
TS=$(date -u +%Y%m%d%H%M%S)
REL=$ROOT/releases/$TS
echo "== mode: $MODE docker, running as $(id -un)"
[[ $MODE == rootful && $EUID -ne 0 ]] && { echo "!! rootful Docker: run this script as root (sudo deploy/deploy.sh)"; exit 1; }

# ---------- directories ----------
OWNER=$([[ $MODE == rootless ]] && echo "$(id -u):$(id -g)" || echo "root:root")
$SUDO install -d -m 700 -o "${OWNER%:*}" -g "${OWNER#*:}" $ROOT
$SUDO install -d -m 700 -o "${OWNER%:*}" -g "${OWNER#*:}" $ROOT/releases
DOWN=$([[ $MODE == rootless ]] && echo "$OWNER" || echo "$APP_UID:$APP_GID")
$SUDO install -d -m 700 -o "${DOWN%:*}" -g "${DOWN#*:}" $ROOT/data $ROOT/backups

# ---------- .env (first run) ----------
port_free() { ! (ss -ltnH 2>/dev/null | awk '{print $4}' | grep -Eq "[:.]$1\$"); }
if [[ ! -f $ROOT/.env ]]; then
  if [[ -f $SRC/.env ]]; then
    install -m 600 "$SRC/.env" $ROOT/.env; echo "== installed $ROOT/.env from $SRC/.env"
  else
    rnd_hex() { head -c 32 /dev/urandom | od -An -tx1 | tr -d ' \n'; }
    P=${APP_PORT:-3500}
    while ! port_free $P; do echo "   port $P is in use"; P=$((P+1)); [[ $P -gt 3599 ]] && { echo "!! no free port in 3500-3599"; exit 1; }; done
    umask 077
    cat > $ROOT/.env <<E2
COMPOSE_PROJECT_NAME=kakara-pms
SECRET_KEY=$(rnd_hex)
BACKUP_KEY=$(head -c 32 /dev/urandom | base64)
CONVEX_URL=
CONVEX_BACKUP_SECRET=$(rnd_hex)
CONVEX_DEPLOY_KEY=
APP_PORT=$P
BIND_IP=${BIND_IP:-0.0.0.0}
COOKIE_SECURE=0
TRUST_PROXY=0
E2
    echo "== generated $ROOT/.env (new SECRET_KEY, BACKUP_KEY, CONVEX_BACKUP_SECRET; port $P; bind ${BIND_IP:-0.0.0.0})"
    echo "   Back up BACKUP_KEY from that file offline: without it, backups made on this server cannot be decrypted."
    echo "   CONVEX_URL is empty: nightly backups stay local until you set it (see README > Backups)."
  fi
fi
PORT=$(env_get APP_PORT)

# ---------- release ----------
$SUDO install -d -m 700 -o "${OWNER%:*}" -g "${OWNER#*:}" "$REL"
tar -C "$SRC" --exclude=.git --exclude=.env --exclude=data --exclude=backups --exclude='convex/node_modules' \
    --exclude='__pycache__' --exclude=test-results --exclude='tests/e2e/out' -cf - . | tar -C "$REL" -xf -
ln -s $ROOT/.env "$REL/.env"
printf 'RELEASE=%s\nDATA_PATH=%s\nBACKUP_PATH=%s\nAPP_UID=%s\nAPP_GID=%s\n' \
  "$TS" "$ROOT/data" "$ROOT/backups" "$APP_UID" "$APP_GID" > "$REL/release.env"

echo "== build kakara-pms:$TS"
docker build -q --target base --build-arg RELEASE=$TS -t kakara-pms:$TS "$REL" >/dev/null
docker build -q --target test --build-arg RELEASE=$TS -t kakara-pms:$TS-test "$REL" >/dev/null
echo "== API tests"
docker run --rm --network none kakara-pms:$TS-test pytest -q -p no:cacheprovider -W ignore::DeprecationWarning tests/api | tail -2
docker rmi -f kakara-pms:$TS-test >/dev/null

PREV=""; [[ -L $ROOT/current ]] && PREV=$(readlink -f $ROOT/current)
if [[ -z $PREV ]] && ! port_free "$PORT"; then echo "!! port $PORT is in use by another program; set APP_PORT in $ROOT/.env"; exit 1; fi
echo "== start $TS (previous: ${PREV:-none})"
if compose "$REL" up -d app && health; then
  ln -sfn "$REL" $ROOT/current.new && mv -T $ROOT/current.new $ROOT/current
  cp "$REL/release.env" $ROOT/release.env
  mkdir -p "$UNIT_DIR"
  for u in kakara-pms.service kakara-pms-backup.service kakara-pms-backup.timer; do install -m 644 "$REL/deploy/$u" "$UNIT_DIR/$u"; done
  $SYSTEMCTL daemon-reload
  $SYSTEMCTL enable kakara-pms.service >/dev/null 2>&1
  $SYSTEMCTL enable --now kakara-pms-backup.timer >/dev/null 2>&1
  if [[ -f $ROOT/data/ADMIN_PASSWORD.txt ]]; then
    mv $ROOT/data/ADMIN_PASSWORD.txt $ROOT/ADMIN_PASSWORD.txt; chown "${OWNER%:*}:${OWNER#*:}" $ROOT/ADMIN_PASSWORD.txt; chmod 600 $ROOT/ADMIN_PASSWORD.txt
    echo "== first admin password: $ROOT/ADMIN_PASSWORD.txt (user: admin) — change it after signing in at /admin"
  fi
  ls -1dt $ROOT/releases/*/ | tail -n +6 | xargs -r rm -rf   # keep the last 5 releases
  if [[ -z $PREV ]]; then
    echo "== first install: loading the Medex drug list (~76 MB download, 1-2 min)"
    compose "$REL" run --rm -T tools python -m scripts.load_medex | tail -1 || echo "!! Medex load failed; re-run later: see README"
  fi
  echo "== OK: release $TS is live: $(health_url | sed 's|/api/health||')  (bind $(env_get BIND_IP):$PORT)"
else
  echo "!! release $TS failed its health check"; compose "$REL" logs --tail 50 app || true
  if [[ -n "$PREV" ]]; then echo "== rolling back to $PREV"; compose "$PREV" up -d app && health && echo "== previous release restored"; fi
  exit 1
fi
