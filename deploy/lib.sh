# Shared setup for deploy.sh / rollback.sh. Works with:
#  - rootful Docker, run as root            -> system systemd units, container runs as user "kakara"
#  - rootless Docker, run as the docker user -> user systemd units (systemctl --user), container uid 0 = that user
ROOT=/opt/kakara-pms

for bin in docker curl tar; do command -v $bin >/dev/null || { echo "!! '$bin' is not installed"; exit 1; }; done

if [[ -z "${DOCKER_HOST:-}" && $EUID -ne 0 && -S /run/user/$(id -u)/docker.sock ]]; then
  export DOCKER_HOST=unix:///run/user/$(id -u)/docker.sock
fi
if [[ "${DOCKER_HOST:-}" == unix:///run/user/* ]]; then MODE=rootless; else MODE=rootful; fi
SUDO=""; [[ $EUID -ne 0 ]] && SUDO="sudo"
docker info >/dev/null 2>&1 || { echo "!! cannot reach the Docker daemon (mode: $MODE). Is Docker running / are you in the docker group?"; exit 1; }
docker compose version >/dev/null 2>&1 || { echo "!! 'docker compose' plugin is missing (apt install docker-compose-plugin)"; exit 1; }

if [[ $MODE == rootless ]]; then
  SYSTEMCTL="systemctl --user"; UNIT_DIR=~/.config/systemd/user; APP_UID=0; APP_GID=0
else
  SYSTEMCTL="$SUDO systemctl"; UNIT_DIR=/etc/systemd/system
  id kakara >/dev/null 2>&1 || $SUDO useradd --system --home-dir $ROOT --shell /usr/sbin/nologin kakara
  APP_UID=$(id -u kakara); APP_GID=$(id -g kakara)
fi

env_get() { grep -E "^$1=" $ROOT/.env 2>/dev/null | tail -1 | cut -d= -f2- | sed "s/^['\"]//; s/['\"]$//"; }
health_url() { local h; h=$(env_get BIND_IP); [[ -z $h || $h == 0.0.0.0 ]] && h=127.0.0.1; echo "http://$h:$(env_get APP_PORT)/api/health"; }
health() { local u; u=$(health_url); for i in $(seq 1 30); do curl -fsS -m 3 "$u" >/dev/null 2>&1 && return 0; sleep 2; done; return 1; }
compose() { docker compose --env-file $ROOT/.env --env-file "$1/release.env" -f "$1/compose.yaml" "${@:2}"; }
