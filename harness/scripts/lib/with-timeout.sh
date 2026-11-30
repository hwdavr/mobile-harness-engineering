#!/usr/bin/env bash
# Run a command with a wall-clock limit (macOS has no coreutils `timeout`).
# Usage: with-timeout.sh <seconds> <command> [args...]
# Exit status is the command's own, or 142 (SIGALRM) when the limit is reached.
set -euo pipefail
[ $# -ge 2 ] || { echo "usage: $0 <seconds> <command> [args...]" >&2; exit 64; }
case "$1" in ''|*[!0-9]*) echo "with-timeout.sh: seconds must be a positive integer, got '$1'" >&2; exit 64 ;; esac
seconds="$1"; shift
exec perl -e 'alarm shift @ARGV; exec @ARGV or die "exec failed: $!\n"' "$seconds" "$@"
