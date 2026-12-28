"""
Summarises a Terraform plan (`terraform show -json` on stdin) as Markdown, by
name only: this repo's logs are public, so no values. Exits 1 if the plan would
delete or replace something that holds data.
"""

import json
import sys

HOLDS_DATA = {"aws_dynamodb_table", "aws_s3_bucket", "aws_cognito_user_pool"}


def check(plan: dict) -> tuple[str, bool]:
    # A failed plan has no changes in it either; never mistake one for "all good".
    if plan.get("errored", True) or not plan.get("complete", False):
        return "**Stopped: the plan is incomplete or failed.**", False
    changes = [
        (rc["address"], rc["type"], rc["change"]["actions"])
        for rc in plan.get("resource_changes", [])
        if rc["mode"] == "managed" and rc["change"]["actions"] != ["no-op"]
    ]
    if not changes:
        return "No infrastructure or API changes.", True
    lines = ["| Change | Resource |", "|---|---|"]
    lines += [f"| {' + '.join(actions)} | `{address}` |" for address, _, actions in changes]
    lost = [address for address, kind, actions in changes if kind in HOLDS_DATA and "delete" in actions]
    if lost:
        lines += ["", f"**Stopped: this would delete data in {', '.join(lost)}.**"]
    return "\n".join(lines), not lost


if __name__ == "__main__":
    summary, safe = check(json.load(sys.stdin))
    print(summary)
    sys.exit(0 if safe else 1)
