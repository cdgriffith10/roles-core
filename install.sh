#!/usr/bin/env bash
set -euo pipefail

REPO_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
CLAUDE_DIR="${HOME}/.claude"
GEMINI_DIR=""
GEMINI_ENABLED="auto"
VAULT_DIR=""
MANIFEST_PATH=""
DRY_RUN=0
ASSUME_YES=0
RUN_CI=0

usage() {
  cat <<'EOF'
Usage: ./install.sh [options]

Consent-based portable installer for roles-core (zero keys, zero hardcoded personal paths).

Options:
  --dry-run             Print planned actions and targets without writing to disk.
  --yes, -y             Accept prompts non-interactively (for automated/CI testing).
  --claude-dir PATH     Target Claude Code config directory (default: ~/.claude).
  --gemini-dir PATH     Target Antigravity config directory (enables agy-roles-sync.py).
  --no-gemini           Skip Antigravity drake-roles plugin sync.
  --vault-dir PATH      Optional plain-markdown vault directory to record in .agent-env.json.
  --manifest PATH       Manifest path for .agent-env.json (default: $PWD/.agent-env.json).
  --run-ci              Run ./ci.sh after installation without prompting.
  --help, -h            Show this help text.
EOF
}

while [ "$#" -gt 0 ]; do
  case "$1" in
    --dry-run)
      DRY_RUN=1
      shift
      ;;
    --yes|-y)
      ASSUME_YES=1
      shift
      ;;
    --claude-dir)
      CLAUDE_DIR="$2"
      shift 2
      ;;
    --gemini-dir)
      GEMINI_DIR="$2"
      GEMINI_ENABLED="yes"
      shift 2
      ;;
    --no-gemini)
      GEMINI_ENABLED="no"
      shift
      ;;
    --vault-dir)
      VAULT_DIR="$2"
      shift 2
      ;;
    --manifest)
      MANIFEST_PATH="$2"
      shift 2
      ;;
    --run-ci)
      RUN_CI=1
      shift
      ;;
    --help|-h)
      usage
      exit 0
      ;;
    *)
      printf 'Unknown option: %s\n' "$1" >&2
      usage >&2
      exit 2
      ;;
  esac
done

if [ "$GEMINI_ENABLED" = "auto" ]; then
  if [ -d "${HOME}/.gemini" ]; then
    GEMINI_DIR="${HOME}/.gemini"
    GEMINI_ENABLED="yes"
  else
    GEMINI_ENABLED="no"
  fi
fi

if [ -z "$MANIFEST_PATH" ]; then
  MANIFEST_PATH="${PWD}/.agent-env.json"
fi

confirm() {
  local prompt="$1"
  if [ "$DRY_RUN" -eq 1 ]; then
    return 0
  fi
  if [ "$ASSUME_YES" -eq 1 ]; then
    printf '%s [y/N] y (via --yes)\n' "$prompt"
    return 0
  fi
  printf '%s [y/N] ' "$prompt"
  local reply=""
  read -r reply || true
  case "$reply" in
    y|Y|yes|YES) return 0 ;;
    *) return 1 ;;
  esac
}

echo "=== roles-core portable installer ==="
echo "Source repo: $REPO_DIR"
echo "Planned targets:"
echo "  - $CLAUDE_DIR/roles/          (copy roles/)"
echo "  - $CLAUDE_DIR/agents/         (symlink/copy top-level role .md files)"
echo "  - $CLAUDE_DIR/subroles/       (copy subroles/)"
echo "  - $CLAUDE_DIR/hooks/          (copy hooks/*.py)"
echo "  - $CLAUDE_DIR/bin/            (symlink bin/jev-route*, bin/grill-panel.py, docs/JEV-ROUTER.md, copy agy-roles-sync.py)"
echo "  - $CLAUDE_DIR/lints/          (copy lints/)"
echo "  - $CLAUDE_DIR/settings.json   (optional: register folder-env-guard.py on PreToolUse & UserPromptSubmit)"
if [ "$GEMINI_ENABLED" = "yes" ] && [ -n "$GEMINI_DIR" ]; then
  echo "  - $GEMINI_DIR/config/plugins/drake-roles/ (sync Antigravity agents via bin/agy-roles-sync.py)"
  if [ -f "$GEMINI_DIR/config/plugins/drake-os/hooks.json" ]; then
    echo "  - $GEMINI_DIR/config/plugins/drake-os/ (optional: symlink folder_env_guard.py + register PreToolUse & PreInvocation)"
  else
    echo "  - $GEMINI_DIR/config/hooks.json (optional: register folder-env-guard on PreToolUse & PreInvocation)"
  fi
fi
if [ -n "$VAULT_DIR" ]; then
  echo "  - $MANIFEST_PATH              (record optional plain-markdown vault: $VAULT_DIR)"
fi
echo ""

if [ "$DRY_RUN" -eq 1 ]; then
  echo "[dry-run] No files written to disk."
  exit 0
fi

if ! confirm "Proceed with writing to the target directories above?"; then
  echo "Aborted by user; nothing written."
  exit 0
fi

mkdir -p "$CLAUDE_DIR/roles" "$CLAUDE_DIR/agents" "$CLAUDE_DIR/subroles" \
         "$CLAUDE_DIR/hooks" "$CLAUDE_DIR/bin" "$CLAUDE_DIR/lints"

cp -R "$REPO_DIR/roles/"* "$CLAUDE_DIR/roles/"
cp -R "$REPO_DIR/subroles/"* "$CLAUDE_DIR/subroles/"
cp -R "$REPO_DIR/lints/"* "$CLAUDE_DIR/lints/"

copy_file() {
  local src="$1"
  local dst="$2"
  if [ -L "$dst" ]; then
    rm -f "$dst"
  fi
  cp "$src" "$dst"
}

for r in analyst ml experimenter engineer builder scout; do
  ln -sf "$CLAUDE_DIR/roles/$r/$r.md" "$CLAUDE_DIR/agents/$r.md"
done
for a in reviewer recon verify finder; do
  copy_file "$REPO_DIR/roles/$a/$a.md" "$CLAUDE_DIR/agents/$a.md"
done

for h in "$REPO_DIR"/hooks/*.py; do
  copy_file "$h" "$CLAUDE_DIR/hooks/$(basename "$h")"
done
chmod +x "$CLAUDE_DIR"/hooks/*.py

chmod +x "$REPO_DIR/bin/jev-route" "$REPO_DIR/bin/jev-route.py" "$REPO_DIR/bin/grill-panel.py" "$REPO_DIR/bin/agy-roles-sync.py"
ln -sf "$REPO_DIR/bin/jev-route" "$CLAUDE_DIR/bin/jev-route"
ln -sf "$REPO_DIR/bin/jev-route.py" "$CLAUDE_DIR/bin/jev-route.py"
ln -sf "$REPO_DIR/bin/test_jev_route.py" "$CLAUDE_DIR/bin/test_jev_route.py"
ln -sf "$REPO_DIR/bin/grill-panel.py" "$CLAUDE_DIR/bin/grill-panel.py"
ln -sf "$REPO_DIR/docs/JEV-ROUTER.md" "$CLAUDE_DIR/bin/JEV-ROUTER.md"
copy_file "$REPO_DIR/bin/agy-roles-sync.py" "$CLAUDE_DIR/bin/agy-roles-sync.py"

if [ "$GEMINI_ENABLED" = "yes" ] && [ -n "$GEMINI_DIR" ]; then
  python3 "$CLAUDE_DIR/bin/agy-roles-sync.py" \
    --src "$CLAUDE_DIR/agents" \
    --plugin-dir "$GEMINI_DIR/config/plugins/drake-roles"
fi

if confirm "Register folder-env-guard.py hooks in $CLAUDE_DIR/settings.json (and Antigravity hooks if enabled)?"; then
  if [ "$CLAUDE_DIR" = "${HOME}/.claude" ]; then
    CLAUDE_HOOK_CMD='python3 "$HOME/.claude/hooks/folder-env-guard.py"'
  else
    CLAUDE_HOOK_CMD="python3 \"$CLAUDE_DIR/hooks/folder-env-guard.py\""
  fi

  python3 - "$CLAUDE_DIR/settings.json" "$CLAUDE_HOOK_CMD" <<'PY'
import json
import sys
from pathlib import Path

settings_path = Path(sys.argv[1])
hook_cmd = sys.argv[2]

data = {}
if settings_path.is_file():
    data = json.loads(settings_path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise SystemExit(f"{settings_path} must contain a JSON object")

hooks = data.setdefault("hooks", {})
if not isinstance(hooks, dict):
    raise SystemExit(f"{settings_path} hooks must be a JSON object")

def _has_guard(entries):
    for item in entries:
        if not isinstance(item, dict):
            continue
        for h in item.get("hooks") or []:
            if isinstance(h, dict) and "folder-env-guard.py" in str(h.get("command", "")):
                return True
    return False

pre = hooks.setdefault("PreToolUse", [])
if not _has_guard(pre):
    pre.append({
        "matcher": "Read|Edit|Write|MultiEdit|NotebookEdit|Glob|Grep|Bash|WebSearch|WebFetch",
        "hooks": [{"type": "command", "command": hook_cmd, "timeout": 10}],
    })

ups = hooks.setdefault("UserPromptSubmit", [])
if not _has_guard(ups):
    ups.append({
        "hooks": [{"type": "command", "command": hook_cmd, "timeout": 10}],
    })

settings_path.parent.mkdir(parents=True, exist_ok=True)
settings_path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
print(f"Registered folder-env-guard.py in {settings_path}")
PY

  if [ "$GEMINI_ENABLED" = "yes" ] && [ -n "$GEMINI_DIR" ]; then
    DRAKE_OS_DIR="$GEMINI_DIR/config/plugins/drake-os"
    if [ -f "$DRAKE_OS_DIR/hooks.json" ]; then
      mkdir -p "$DRAKE_OS_DIR/scripts"
      ln -sf "$REPO_DIR/hooks/folder-env-guard.py" "$DRAKE_OS_DIR/scripts/folder_env_guard.py"
      python3 - "$DRAKE_OS_DIR/hooks.json" <<'PY'
import json
import sys
from pathlib import Path

hooks_path = Path(sys.argv[1])
data = json.loads(hooks_path.read_text(encoding="utf-8"))
if not isinstance(data, dict):
    raise SystemExit(f"{hooks_path} must contain a JSON object")

plugin = data.setdefault("drake-os", {})
cmd = "python3 ./scripts/folder_env_guard.py"

pre = plugin.setdefault("PreToolUse", [])
has_pre = any(
    isinstance(item, dict)
    and any(isinstance(h, dict) and "folder_env_guard.py" in str(h.get("command", "")) for h in (item.get("hooks") or []))
    for item in pre
)
if not has_pre:
    pre.append({
        "matcher": "run_command|read_file|edit_file|write_file|search_web|read_url_content",
        "hooks": [{"type": "command", "command": cmd, "timeout": 10}],
    })

pre_inv = plugin.setdefault("PreInvocation", [])
has_inv = any(
    isinstance(item, dict) and "folder_env_guard.py" in str(item.get("command", ""))
    for item in pre_inv
)
if not has_inv:
    pre_inv.append({
        "type": "command",
        "command": cmd,
        "timeout": 10,
    })

hooks_path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
print(f"Registered folder_env_guard.py in {hooks_path}")
PY
    else
      python3 - "$GEMINI_DIR/config/hooks.json" "$CLAUDE_HOOK_CMD" <<'PY'
import json
import sys
from pathlib import Path

hooks_path = Path(sys.argv[1])
hook_cmd = sys.argv[2]
data = {}
if hooks_path.is_file():
    data = json.loads(hooks_path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise SystemExit(f"{hooks_path} must contain a JSON object")

plugin = data.setdefault("folder-env-guard", {})
pre = plugin.setdefault("PreToolUse", [])
has_pre = any(
    isinstance(item, dict)
    and any(isinstance(h, dict) and "folder-env-guard.py" in str(h.get("command", "")) for h in (item.get("hooks") or []))
    for item in pre
)
if not has_pre:
    pre.append({
        "matcher": "run_command|read_file|edit_file|write_file|search_web|read_url_content",
        "hooks": [{"type": "command", "command": hook_cmd, "timeout": 10}],
    })

pre_inv = plugin.setdefault("PreInvocation", [])
has_inv = any(
    isinstance(item, dict) and "folder-env-guard.py" in str(item.get("command", ""))
    for item in pre_inv
)
if not has_inv:
    pre_inv.append({
        "type": "command",
        "command": hook_cmd,
        "timeout": 10,
    })

hooks_path.parent.mkdir(parents=True, exist_ok=True)
hooks_path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
print(f"Registered folder-env-guard in {hooks_path}")
PY
    fi
  fi
fi

if [ -z "$VAULT_DIR" ] && [ "$ASSUME_YES" -eq 0 ]; then
  if confirm "Configure an optional plain-markdown brain vault path in $MANIFEST_PATH?"; then
    printf 'Enter plain-markdown vault path (leave blank to skip): '
    read -r VAULT_DIR || true
  fi
fi

if [ -n "$VAULT_DIR" ]; then
  python3 - "$MANIFEST_PATH" "$VAULT_DIR" <<'PY'
import json
import sys
from pathlib import Path

manifest_path = Path(sys.argv[1])
vault_path = str(Path(sys.argv[2]).expanduser())
data = {"fs_scope": "cwd", "vaults": [], "network": "finder-only"}
if manifest_path.is_file():
    try:
        loaded = json.loads(manifest_path.read_text(encoding="utf-8"))
        if isinstance(loaded, dict):
            data.update(loaded)
    except ValueError:
        pass
vaults = list(data.get("vaults") or [])
if vault_path not in vaults:
    vaults.append(vault_path)
data["vaults"] = vaults
manifest_path.parent.mkdir(parents=True, exist_ok=True)
manifest_path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
print(f"Updated {manifest_path} with vault {vault_path}")
PY
fi

if [ "$RUN_CI" -eq 1 ]; then
  (cd "$REPO_DIR" && ./ci.sh)
elif [ "$ASSUME_YES" -eq 0 ]; then
  if confirm "Run ./ci.sh now to verify all tests?"; then
    (cd "$REPO_DIR" && ./ci.sh)
  fi
else
  echo "Install complete. Run ./ci.sh (or pass --run-ci) to execute the test suite."
fi
