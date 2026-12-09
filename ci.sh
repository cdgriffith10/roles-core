#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
python3 bin/test_jev_route.py -v
python3 bin/test_agy_roles_sync.py -v
python3 hooks/test_agent_perms.py -v
python3 hooks/test_folder_env_guard.py -v
python3 lints/builder/python/test_python_lint.py -v
python3 bin/test_grill_panel.py -v
python3 hooks/test_grill_panel_hook.py -v
python3 hooks/test_grounding_guard.py -v
