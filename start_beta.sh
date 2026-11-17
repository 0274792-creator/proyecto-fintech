#!/usr/bin/env bash
# Launch a private MarketLens beta on a free https://*.trycloudflare.com address.
#
# - Free: Cloudflare "quick tunnel", no account, no domain purchase, no open ports.
# - Private: the app is invisible without the invite link (MARKETLENS_BETA_TOKEN).
#   Visitors without it get no response at all (the connection just closes).
#   The invite code is kept in .beta/ and stays the same across restarts.
# - Runs on this computer: the beta is online only while this script is running.
#   The trycloudflare.com address changes each time it starts.
#
# Usage:  ./start_beta.sh            (Ctrl+C to stop)
#         NEW_INVITE=1 ./start_beta.sh   (revoke old links: generate a new invite code)
#         INVITE=my-own-secret-code ./start_beta.sh   (choose the code yourself, 16+ characters)
set -euo pipefail

ROOT="$(cd "$(dirname "$0")" && pwd)"
APP_DIR="$ROOT/market_data_exports"
PY="$ROOT/.venv/bin/python"
CLOUDFLARED="${CLOUDFLARED:-$ROOT/.tools/cloudflared}"
PORT="${PORT:-8000}"
STATE="$ROOT/.beta"

if [ ! -x "$PY" ]; then
  echo "Missing Python environment. Run once:"
  echo "  python3 -m venv .venv && .venv/bin/pip install -r market_data_exports/requirements.txt"
  exit 1
fi
if [ ! -x "$CLOUDFLARED" ]; then
  echo "Missing cloudflared. Download it once (Apple Silicon):"
  echo "  mkdir -p .tools && curl -L https://github.com/cloudflare/cloudflared/releases/latest/download/cloudflared-darwin-arm64.tgz | tar -xz -C .tools"
  exit 1
fi
if lsof -nP -iTCP:"$PORT" -sTCP:LISTEN >/dev/null 2>&1; then
  echo "Port $PORT is already in use. Stop the other MarketLens server or run: PORT=8001 ./start_beta.sh"
  exit 1
fi

mkdir -p "$STATE" && chmod 700 "$STATE"
TOKEN_FILE="$STATE/invite_token"
if [ -n "${INVITE:-}" ]; then
  if ! printf '%s' "$INVITE" | grep -Eq '^[A-Za-z0-9_-]{16,}$'; then
    echo "INVITE must be at least 16 characters: letters, digits, '-' or '_'."
    exit 1
  fi
  printf '%s\n' "$INVITE" > "$TOKEN_FILE"
elif [ ! -s "$TOKEN_FILE" ] || [ "${NEW_INVITE:-0}" = "1" ]; then
  "$PY" -c 'import secrets; print(secrets.token_urlsafe(18))' > "$TOKEN_FILE"
fi
chmod 600 "$TOKEN_FILE"
TOKEN="$(cat "$TOKEN_FILE")"

LOG="$STATE/tunnel.log"
"$CLOUDFLARED" tunnel --no-autoupdate --url "http://127.0.0.1:$PORT" > "$LOG" 2>&1 &
TUNNEL_PID=$!
APP_PID=""
cleanup() { kill "$TUNNEL_PID" ${APP_PID:+"$APP_PID"} 2>/dev/null || true; }
trap cleanup EXIT INT TERM

URL=""
for _ in $(seq 1 45); do
  URL="$(grep -oE 'https://[a-z0-9-]+\.trycloudflare\.com' "$LOG" | head -1 || true)"
  [ -n "$URL" ] && break
  sleep 1
done
if [ -z "$URL" ]; then
  echo "The tunnel did not start. Details: $LOG"
  exit 1
fi

cd "$APP_DIR"
MARKETLENS_BETA_TOKEN="$TOKEN" \
MARKETLENS_PUBLIC_URL="$URL" \
MARKETLENS_TRUST_PROXY=true \
PORT="$PORT" \
"$PY" -W ignore app.py > "$STATE/app.log" 2>&1 &
APP_PID=$!
echo "$URL/?invite=$TOKEN" > "$STATE/invite_link"

echo
echo "MarketLens private beta is live while this terminal stays open."
echo "  Invite link (share only with people you choose):"
echo "    $URL/?invite=$TOKEN"
echo "  Without the invite the site does not answer at all (it looks offline)."
echo "  Plans use the simulated checkout (no charges). Logs: $STATE/"
echo "  Ctrl+C to stop."
wait "$APP_PID"
