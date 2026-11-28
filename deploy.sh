#!/data/data/com.termux/files/usr/bin/bash
# Run from an unpacked release in Termux.
set -Eeuo pipefail
umask 077

prefix="${PREFIX:-/data/data/com.termux/files/usr}"
export PATH="$prefix/bin:$PATH"
release=$(cd "$(dirname "$0")" && pwd)
base="$HOME/norden"
run="$base/run"
nginx_config="$prefix/etc/nginx/alcatel-web.conf"
boot="$HOME/.termux/boot/start-norden"
lan="${NORDEN_LAN:-192.168.0.0/24}"
router="${NORDEN_ROUTER:-192.168.0.1}"
mkdir -p "$run" "$base/data" "${boot%/*}"
exec 9>"$run/deploy.lock"
if ! flock -n 9; then
    echo "Another Norden deployment is in progress." >&2
    exit 2
fi

case "$release" in "$base"/releases/*) ;; *) echo "Unpack the release into $base/releases first." >&2; exit 2 ;; esac
test -r "$release/dist/index.html"
test -r "$release/dist/recipe-catalog.json"
test -r "$release/server.py"
test -r "$release/calendar_export.py"
for module in accounts finance health private_input; do test -r "$release/$module.py"; done
[[ "$lan" =~ ^[0-9.]+/[0-9]{1,2}$ && "$router" =~ ^[0-9.]+$ ]]
wheel="$release/waitress-3.0.2-py3-none-any.whl"
printf '%s  %s\n' 'c56d67fd6e87c2ee598b76abdd4e96cfad1f24cacdea5078d382b1f9d7b5ed2e' "$wheel" | sha256sum -c -
python -m pip install --no-index --no-deps --target "$release/vendor" "$wheel"

txn=$(mktemp -d "$run/deploy.XXXXXX")
previous=$(readlink -f "$base/current" 2>/dev/null || true)
if [[ -f "$nginx_config" ]]; then cp -p "$nginx_config" "$txn/nginx-before"; fi
if [[ -f "$boot" ]]; then cp -p "$boot" "$txn/boot-before"; fi
changed=0
started_nginx=0

stop_api() {
    local pid command
    [[ -r "$run/api.pid" ]] || return 0
    read -r pid < "$run/api.pid" || return 0
    if [[ "$pid" =~ ^[0-9]+$ && -r "/proc/$pid/cmdline" ]]; then
        command=$(tr '\0' ' ' < "/proc/$pid/cmdline" 2>/dev/null || true)
        if [[ "$command" == *"$base/releases/"*"/server.py "* ]]; then
            kill "$pid" 2>/dev/null || true
            for _ in {1..25}; do
                kill -0 "$pid" 2>/dev/null || break
                sleep .1
            done
        fi
    fi
    rm -f "$run/api.pid"
}

point_to() {
    ln -s "$1" "$txn/next"
    mv -Tf "$txn/next" "$base/current"
}

start_api() {
    nohup "$boot" </dev/null >/dev/null 2>&1 9>&- &
}

cleanup() {
    local code=$?
    if (( code != 0 && changed )); then
        set +e
        stop_api
        if (( started_nginx )); then nginx -s quit -c "$nginx_config"; fi
        if [[ -f "$txn/nginx-before" ]]; then cp -p "$txn/nginx-before" "$nginx_config"; else rm -f "$nginx_config"; fi
        if [[ -d "$previous" ]]; then point_to "$previous"; else rm -f "$base/current"; fi
        if [[ -f "$txn/boot-before" ]]; then
            cp -p "$txn/boot-before" "$boot"
            start_api
        else
            rm -f "$boot"
        fi
        if [[ -f "$nginx_config" ]]; then nginx -s reload -c "$nginx_config"; fi
    fi
    rm -f "$txn/nginx-before" "$txn/nginx-before-install" "$txn/boot-before" "$txn/nginx-candidate" "$txn/boot-candidate" "$txn/next" "$txn/db-backup" "$txn/previous-assets"
    rmdir "$txn"
    return "$code"
}
trap cleanup EXIT

nginx_source="$nginx_config"
if [[ ! -f "$nginx_source" ]]; then
    nginx_source="$txn/nginx-before-install"
    cat > "$nginx_source" <<NGINX
worker_processes 1;
pid $prefix/tmp/norden-nginx.pid;
events { worker_connections 128; }
http {
    include $prefix/etc/nginx/mime.types;
    server {
        listen 8080;
        root $HOME/www;
        location / { try_files \$uri \$uri/ /index.html; }
    }
}
NGINX
fi

awk -v from="$HOME/www;" -v to="$base/current/dist;" '
    $1 == "root" && $2 == from {
        print "        root " to
        print "        # Norden API"
        print "        gzip on;"
        print "        gzip_types text/css application/javascript application/json image/svg+xml;"
        print "        add_header X-Content-Type-Options nosniff always;"
        print "        add_header Referrer-Policy no-referrer always;"
        print "        location ^~ /api/ {"
        print "            client_max_body_size 64k;"
        print "            proxy_set_header Host $http_host;"
        print "            proxy_set_header X-Forwarded-Proto $scheme;"
        print "            proxy_set_header X-Forwarded-For $remote_addr;"
        print "            proxy_pass http://127.0.0.1:8091;"
        print "        }"
        next
    }
    $1 == "location" && $2 == "^~" && $3 == "/api/" { norden_api = 1 }
    norden_api && $1 == "}" { norden_api = 0 }
    norden_api && $1 == "proxy_set_header" && ($2 == "X-Forwarded-Proto" || $2 == "X-Forwarded-For") { next }
    norden_api && $1 == "proxy_set_header" && $2 == "Host" && $3 == "$http_host;" {
        print
        print "            proxy_set_header X-Forwarded-Proto $scheme;"
        print "            proxy_set_header X-Forwarded-For $remote_addr;"
        next
    }
    { print }
' "$nginx_source" > "$txn/nginx-candidate"
grep -Fq "root $base/current/dist;" "$txn/nginx-candidate"
grep -Fq 'proxy_pass http://127.0.0.1:8091;' "$txn/nginx-candidate"
grep -Fq 'proxy_set_header X-Forwarded-Proto $scheme;' "$txn/nginx-candidate"
nginx -t -c "$txn/nginx-candidate"

# Keep the prior build's hashed assets available to browsers opened before a deploy.
for asset in "$release/dist/assets/"*; do basename "$asset"; done > "$release/current-assets.txt"
if [[ -d "$previous/dist/assets" && -d "$release/dist/assets" ]]; then
    if [[ -r "$previous/current-assets.txt" ]]; then
        names_file="$previous/current-assets.txt"
    else
        names_file="$txn/previous-assets"
        for asset in "$previous/dist/assets/"*; do basename "$asset"; done > "$names_file"
    fi
    while IFS= read -r name; do
        if [[ -f "$previous/dist/assets/$name" && ! -e "$release/dist/assets/$name" ]]; then
            cp -p "$previous/dist/assets/$name" "$release/dist/assets/$name"
        fi
    done < "$names_file"
fi

cat > "$txn/boot-candidate" <<BOOT
#!$prefix/bin/bash
set -eu
base="\$HOME/norden"
release="\$(readlink -f "\$base/current")"
printf '%s\n' "\$\$" > "\$base/run/api.pid"
exec >> "\$base/run/api.log" 2>&1
export PYTHONPATH="\$release/vendor"
if [[ -r "\$base/server-name" ]]; then
    export NORDEN_SERVER_NAME="\$(<"\$base/server-name")"
fi
if [[ -r "\$base/server.env" ]]; then
    set -a
    source "\$base/server.env"
    set +a
fi
if [[ -f "$prefix/etc/nginx/alcatel-web.conf" ]] && [[ ! -s "$prefix/tmp/norden-nginx.pid" ]]; then
    if grep -Fxq "pid $prefix/tmp/norden-nginx.pid;" "$prefix/etc/nginx/alcatel-web.conf"; then
        nginx -c "$prefix/etc/nginx/alcatel-web.conf" || true
    fi
fi
exec "$prefix/bin/python" "\$release/server.py" --db "\$base/data/norden.sqlite3" --lan "$lan" --router "$router"
BOOT
chmod 700 "$txn/boot-candidate"

if [[ -s "$base/data/norden.sqlite3" ]]; then
    python - "$base/data/norden.sqlite3" "$txn/db-backup" <<'PY'
from contextlib import closing
import sqlite3
import sys

with closing(sqlite3.connect(sys.argv[1])) as source, closing(sqlite3.connect(sys.argv[2])) as backup:
    source.backup(backup)
PY
    mv -f "$txn/db-backup" "$base/data/pre-deploy-backup.sqlite3"
fi
changed=1
stop_api
point_to "$release"
cp -p "$txn/boot-candidate" "$boot"
start_api
for _ in {1..20}; do
    if curl -fsS --max-time 2 http://127.0.0.1:8091/api/health; then break; fi
    sleep .5
done
curl -fsS --max-time 2 http://127.0.0.1:8091/api/health >/dev/null
cp -p "$txn/nginx-candidate" "$nginx_config"
if [[ -f "$txn/nginx-before" ]]; then
    if ! nginx -s reload -c "$nginx_config"; then
        nginx -c "$nginx_config" 9>&-
        started_nginx=1
    fi
else
    nginx -c "$nginx_config" 9>&-
    started_nginx=1
fi
for _ in {1..12}; do
    if curl -fsS --max-time 2 http://127.0.0.1:8080/api/health >/dev/null; then break; fi
    sleep .5
done
curl -fsS --max-time 2 http://127.0.0.1:8080/api/health
printf '\nNorden is deployed.\n'
