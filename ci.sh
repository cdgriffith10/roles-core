#!/usr/bin/env bash
set -euo pipefail
python3 bin/test_jev_route.py -v
python3 hooks/test_agent_perms.py -v
python3 lints/builder/python/test_python_lint.py -v
