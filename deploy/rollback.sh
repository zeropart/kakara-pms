#!/usr/bin/env bash
# Switch back to an earlier release:  deploy/rollback.sh [/opt/kakara-pms/releases/<timestamp>]
# (default: the newest release that is not the current one). Same user/mode as deploy.sh.
set -euo pipefail
source "$(cd "$(dirname "$0")" && pwd)/lib.sh"
CUR=$(readlink -f $ROOT/current)
TARGET=${1:-$(ls -1dt $ROOT/releases/*/ | sed 's:/$::' | grep -vx "$CUR" | head -1)}
TARGET=$(readlink -f "$TARGET")
echo "rolling back: $CUR -> $TARGET"
compose "$TARGET" up -d app
ln -sfn "$TARGET" $ROOT/current.new && mv -T $ROOT/current.new $ROOT/current
cp "$TARGET/release.env" $ROOT/release.env
health && echo "healthy: $(health_url)" || { echo "health check failed"; exit 1; }
