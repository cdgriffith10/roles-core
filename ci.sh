#!/usr/bin/env bash
set -euo pipefail
python3 bin/test_jev_route.py -v
python3 hooks/test_agent_perms.py -v
