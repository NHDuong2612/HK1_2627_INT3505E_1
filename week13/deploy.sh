#!/usr/bin/env bash
set -euo pipefail

sha=${1:-}
repository=${2:-}
repository=${repository,,}
if [[ $# != 2 || ! $sha =~ ^[0-9a-f]{40}$ || ! $repository =~ ^[a-z0-9_.-]+/[a-z0-9_.-]+$ ]]; then
    echo 'Usage: deploy.sh <commit-sha> <owner/repository>' >&2
    exit 2
fi

service=week13-api
image="ghcr.io/$repository:$sha"
health_url=http://127.0.0.1:8000/healthz

wait_until_ready() {
    for ((attempt = 1; attempt <= 15; attempt++)); do
        if [[ $(curl --silent --output /dev/null --write-out '%{http_code}' --max-time 2 "$health_url") == 200 ]]; then
            return 0
        fi
        sleep 1
    done
    return 1
}

docker pull "$image"
previous=$(docker ps -aq --filter "name=^/${service}$")
backup="${service}-previous-${previous}"
if [[ -n $previous ]]; then
    docker rename "$previous" "$backup"
fi

rollback() {
    if [[ -n $previous ]]; then
        if docker rename "$backup" "$service" && docker start "$previous" && wait_until_ready; then
            echo 'Previous container restored.' >&2
        else
            echo 'Could not restore a ready previous container.' >&2
        fi
    fi
}

if [[ -n $previous ]] && ! docker stop "$previous"; then
    rollback
    exit 1
fi

if docker run -d --name "$service" --restart unless-stopped \
    -p 127.0.0.1:8000:8000 "$image" && wait_until_ready; then
    if [[ -n $previous ]]; then
        docker rm "$previous"
    fi
    echo "Deployed $image"
    exit 0
fi

echo "Deployment failed for $image" >&2
docker logs --tail 30 "$service" >&2 || true
docker rm -f "$service" || true
rollback
exit 1
