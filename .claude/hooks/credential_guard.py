import json
import sys
import re

data = json.load(sys.stdin)
cmd = data.get("tool_input", {}).get("command", "")

if re.search(r"\.env\b|secrets/|id_rsa|\.aws/credentials", cmd):
    sys.stderr.write(
        "credential_guard: command touches a secret location. "
        "Escalate to a human (BASE_CONSTITUTION §2.3).\n"
    )
    sys.exit(2)
