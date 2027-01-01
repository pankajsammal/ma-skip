#!/bin/sh
# Saves your Music Assistant long-lived token for Docker Compose. The input is hidden.
cd "$(dirname "$0")" || exit 1
printf 'Paste the Music Assistant token, then press Enter: '
stty -echo
read -r token
stty echo
echo
[ -n "$token" ] || { echo "Nothing entered."; exit 1; }
mkdir -p config
(umask 077; printf '%s' "$token" > config/token)
docker compose up -d --build --force-recreate && sleep 6 && docker compose logs --tail 3
