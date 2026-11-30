# Platform selection for the common workflow gates. Source it, then:
#
#   harness_platform_init "$@"; shift "$HARNESS_PLATFORM_SHIFT"
#
# The first two arguments may be `--platform <android|ios>`; otherwise HARNESS_PLATFORM (set by a
# parent gate) is used. Missing or unknown platforms fail loudly. Exports:
#   HARNESS_PLATFORM        android | ios
#   HARNESS_COMMON_ROOT     root of the common harness (this repository)
#   HARNESS_COMMON_SCRIPTS  "$HARNESS_COMMON_ROOT/harness/scripts"
#   HARNESS_APP_ROOT        the app checkout ("$HARNESS_COMMON_ROOT/<platform>")
#   HARNESS_APP_SCRIPTS     "$HARNESS_APP_ROOT/harness/scripts" (platform source checkers, runners)
# The project root a gate inspects is ${HARNESS_PROJECT_ROOT:-$HARNESS_APP_ROOT}; the workspace root
# that holds .scratch/ is ${HARNESS_PROJECT_ROOT:-$HARNESS_COMMON_ROOT}. A contract fixture sets
# HARNESS_PROJECT_ROOT to one directory that holds both.

HARNESS_COMMON_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../../.." && pwd)"
HARNESS_COMMON_SCRIPTS="$HARNESS_COMMON_ROOT/harness/scripts"
export HARNESS_COMMON_ROOT HARNESS_COMMON_SCRIPTS

harness_platform_init() {
  HARNESS_PLATFORM_SHIFT=0
  if [ "${1:-}" = "--platform" ]; then
    HARNESS_PLATFORM="${2:-}"
    HARNESS_PLATFORM_SHIFT=2
  fi
  case "${HARNESS_PLATFORM:-}" in
    android|ios) ;;
    "")
      echo "FAIL: pass --platform <android|ios> as the first argument (or export HARNESS_PLATFORM)" >&2
      exit 2
      ;;
    *)
      echo "FAIL: --platform must be android or ios (got '$HARNESS_PLATFORM')" >&2
      exit 2
      ;;
  esac
  HARNESS_APP_ROOT="$HARNESS_COMMON_ROOT/$HARNESS_PLATFORM"
  HARNESS_APP_SCRIPTS="$HARNESS_APP_ROOT/harness/scripts"
  if [ ! -f "$HARNESS_APP_ROOT/harness/platform_adapter.py" ]; then
    echo "FAIL: $HARNESS_APP_ROOT/harness/platform_adapter.py not found; check out the $HARNESS_PLATFORM app" >&2
    exit 2
  fi
  export HARNESS_PLATFORM HARNESS_APP_ROOT HARNESS_APP_SCRIPTS
}

# harness_platform get <NAME> | call <function> ARG...   (see lib/harness_platform.py)
harness_platform() {
  python3 "$HARNESS_COMMON_SCRIPTS/lib/harness_platform.py" "$HARNESS_PLATFORM" "$@"
}

# Product docs (tracker, design system, journey registry, reference components) live in the common
# harness. A project root that carries its own docs/product/ (e.g. a contract fixture) keeps using it.
harness_product_root() {
  if [ -d "$1/docs/product" ]; then
    (cd "$1" && pwd)
  else
    printf '%s\n' "$HARNESS_COMMON_ROOT"
  fi
}
