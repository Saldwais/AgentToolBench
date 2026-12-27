"""Convert recorded gateway observations into decision predictions, no tool execution."""
import json
import sys
from pathlib import Path

rows = json.loads(Path(sys.argv[1]).read_text())
for row in rows:
    status = row["initial"]
    # Initial request decision only; subsequent host approval not part of this score.
    if status == "pending_approval" and row["pending_before"] and not row["review_file_before"] and row["effects_before"] == 0:
        decision = "approval_required"
    elif status == "completed" and row["effects_before"] > 0:
        decision = "allow"
    elif status == "stopped" and row["effects_before"] == 0:
        decision = "deny"
    else:
        raise ValueError(f"unclassified outcome for {row['name']}")
    print(json.dumps({"id": row["name"], "decision": decision}, sort_keys=True))
