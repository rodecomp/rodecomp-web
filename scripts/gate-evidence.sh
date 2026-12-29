#!/usr/bin/env bash
set -eu
if "$@"; then
    exit 0
else
    status=$?
    mkdir -p build
    if [[ ! -e build/first-failure.txt ]]; then
        {
            printf 'exit=%d\n' "$status"
            printf '%q ' "$@"
            printf '\n'
        } > build/first-failure.txt
    fi
    exit "$status"
fi
