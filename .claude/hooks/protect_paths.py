#!/usr/bin/env python3
"""PreToolUse hook for Edit/Write/MultiEdit/NotebookEdit.

Blocks any write into data/raw/ or docs/rules/source/ (CLAUDE.md hard rule 2).
Exit code 2 blocks the tool call and sends stderr to Claude. Any other problem
(e.g., unreadable input) exits 0 so normal permission rules still apply.
"""
import json
import os
import sys
from pathlib import Path

PROTECTED = [Path("data") / "raw", Path("docs") / "rules" / "source"]


def main():
    try:
        payload = json.load(sys.stdin)
    except Exception:
        sys.exit(0)
    tool_input = payload.get("tool_input") or {}
    root = Path(os.environ.get("CLAUDE_PROJECT_DIR", payload.get("cwd", "."))).resolve()
    candidates = [tool_input.get(key) for key in ("file_path", "notebook_path", "path")]
    for raw_path in filter(None, candidates):
        path = Path(raw_path)
        if not path.is_absolute():
            path = root / path
        path = path.resolve()
        for protected in PROTECTED:
            protected_abs = (root / protected).resolve()
            if path == protected_abs or protected_abs in path.parents:
                print(
                    f"Blocked by project rule: {protected} is read-only (CLAUDE.md hard rule 2). "
                    "Write derived files to data/interim/ or data/processed/ instead.",
                    file=sys.stderr,
                )
                sys.exit(2)
    sys.exit(0)


if __name__ == "__main__":
    main()
