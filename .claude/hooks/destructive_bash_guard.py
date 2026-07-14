import json
import sys
import re

data = json.load(sys.stdin)
cmd = data.get("tool_input", {}).get("command", "")

if re.search(r"push\s+(-f|--force)|reset\s+--hard|rm\s+-[a-z]*r[a-z]*f", cmd):
    sys.stderr.write(
        "destructive_bash_guard: irreversible action detected. "
        "Present it to the human instead of running it (BASE_CONSTITUTION §2.1).\n"
    )
    sys.exit(2)
