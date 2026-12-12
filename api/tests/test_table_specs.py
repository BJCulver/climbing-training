"""
scripts/local_tables.py mirrors the Terraform so tests run against the
same key schemas prod will have. This fails if the two drift.
"""

import re
from pathlib import Path

from scripts.local_tables import TABLE_SPECS

TERRAFORM = (Path(__file__).parents[2] / "infra/modules/data/main.tf").read_text()


def _resource_block(logical: str) -> str:
    match = re.search(
        rf'resource "aws_dynamodb_table" "{logical}" \{{(.*?)\n\}}', TERRAFORM, re.DOTALL
    )
    assert match, f"no Terraform resource for table {logical!r}"
    return match.group(1)


def _attr(block: str, name: str) -> str | None:
    match = re.search(rf'^\s*{name}\s*=\s*"([^"]+)"', block, re.MULTILINE)
    return match.group(1) if match else None


def test_every_spec_has_a_terraform_table_and_vice_versa():
    terraform_tables = set(re.findall(r'resource "aws_dynamodb_table" "(\w+)"', TERRAFORM))
    assert terraform_tables == set(TABLE_SPECS)


def test_key_schemas_match_terraform():
    for logical, (hash_key, range_key, gsis) in TABLE_SPECS.items():
        block = _resource_block(logical)
        table_part = block.split("global_secondary_index")[0]
        assert _attr(table_part, "hash_key") == hash_key, logical
        assert _attr(table_part, "range_key") == range_key, logical

        gsi_blocks = block.split("global_secondary_index")[1:]
        assert len(gsi_blocks) == len(gsis), logical
        for (name, gsi_hash, gsi_range), gsi_block in zip(gsis, gsi_blocks, strict=True):
            assert _attr(gsi_block, "name") == name, logical
            assert _attr(gsi_block, "hash_key") == gsi_hash, logical
            assert _attr(gsi_block, "range_key") == gsi_range, logical
