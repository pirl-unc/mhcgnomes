"""Regression tests for IPD-MHC off-by-one Mamu-A/Mamu-B history exclusions (#342)."""

import importlib.util
import json
import sys
from pathlib import Path

import pytest

from mhcgnomes import parse

SPEC = importlib.util.spec_from_file_location(
    "alias_generator_342", Path(__file__).parents[1] / "scripts/combine_allele_aliases.py"
)
generator = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = generator
SPEC.loader.exec_module(generator)


@pytest.mark.parametrize(
    "raw,expected",
    [
        # Formerly redirected to wrong +1 alleles by IPD-MHC's shifted previous column
        ("Mamu-B*02", "Mamu-B*002"),
        ("Mamu-B*05", "Mamu-B*005"),
        ("Mamu-B*06", "Mamu-B*006"),
        ("Mamu-B*07", "Mamu-B*007"),
        ("Mamu-B*19", "Mamu-B*019"),
        ("Mamu-B*21", "Mamu-B*021"),
        ("Mamu-B*22", "Mamu-B*022"),
        ("Mamu-B*24", "Mamu-B*024"),
        ("Mamu-B*27", "Mamu-B*027"),
        ("Mamu-B*28", "Mamu-B*028"),
        ("Mamu-B*37", "Mamu-B*037"),
        ("Mamu-B*38", "Mamu-B*038"),
        ("Mamu-B*41", "Mamu-B*041"),
        ("Mamu-B*43", "Mamu-B*043"),
        ("Mamu-B*44", "Mamu-B*044"),
        ("Mamu-B*46", "Mamu-B*046"),
        ("Mamu-B*48", "Mamu-B*048"),
        ("Mamu-B*49", "Mamu-B*049"),
        ("Mamu-B*54", "Mamu-B*054"),
        ("Mamu-B*55", "Mamu-B*055"),
        ("Mamu-B*57", "Mamu-B*057"),
        ("Mamu-B*61", "Mamu-B*061"),
        ("Mamu-B*63", "Mamu-B*063"),
        ("Mamu-B*64", "Mamu-B*064"),
        ("Mamu-B*65", "Mamu-B*065"),
        ("Mamu-B*67", "Mamu-B*067"),
        ("Mamu-B*68", "Mamu-B*068"),
        ("Mamu-B*69", "Mamu-B*069"),
        ("Mamu-B*70", "Mamu-B*070"),
        ("Mamu-B*71", "Mamu-B*071"),
        ("Mamu-A*24", "Mamu-A*24"),
        # 4-digit/5-digit B alleles formerly redirected to the adjacent allele
        ("Mamu-B*0602", "Mamu-B*006:02"),
        ("Mamu-B*0702", "Mamu-B*007:02"),
        ("Mamu-B*0703", "Mamu-B*007:03"),
        ("Mamu-B*3002", "Mamu-B*030:02"),
        ("Mamu-B*3601", "Mamu-B*036:01"),
        ("Mamu-B*3602", "Mamu-B*036:02"),
        ("Mamu-B*4501", "Mamu-B*045:01"),
        ("Mamu-B*4502", "Mamu-B*045:02"),
        ("Mamu-B*4701", "Mamu-B*047:01"),
        ("Mamu-B*4702", "Mamu-B*047:02"),
        ("Mamu-B*5002", "Mamu-B*050:02"),
        ("Mamu-B*5301", "Mamu-B*053:01"),
        ("Mamu-B*5302", "Mamu-B*053:02"),
        ("Mamu-B*5802", "Mamu-B*058:02"),
        ("Mamu-B*6002", "Mamu-B*060:02"),
    ],
)
def test_off_by_one_mamu_names_no_longer_redirect_to_wrong_allele(raw, expected):
    assert parse(raw, use_allele_aliases=True).to_string() == expected


@pytest.mark.parametrize(
    "raw,expected",
    [
        # Genuine renames preserved (NHP02252, NHP02259, NHP02277)
        ("Mamu-B*20", "Mamu-B*068:06"),
        ("Mamu-B*020:01", "Mamu-B*068:06"),
        ("Mamu-B*02001", "Mamu-B*068:06"),
        ("Mamu-B*26", "Mamu-B*057:05:01:01"),
        ("Mamu-B*026:01", "Mamu-B*057:05:01:01"),
        ("Mamu-B*02601", "Mamu-B*057:05:01:01"),
        ("Mamu-B*40", "Mamu-B*015:04:01:01"),
        ("Mamu-B*040:01", "Mamu-B*015:04:01:01"),
        ("Mamu-B*4001", "Mamu-B*015:04:01:01"),
        # ENA-verified Otting 2005 A2*05 / A3*13 alleles (AJ551316-AJ551321, AJ542570)
        ("Mamu-A*0506", "Mamu-A2*05:06"),
        ("Mamu-A*05:06", "Mamu-A2*05:06"),
        ("Mamu-A*0507", "Mamu-A2*05:07"),
        ("Mamu-A*05:07", "Mamu-A2*05:07"),
        ("Mamu-A*0509", "Mamu-A2*05:09"),
        ("Mamu-A*05:09", "Mamu-A2*05:09"),
        ("Mamu-A*0510", "Mamu-A2*05:10"),
        ("Mamu-A*05:10", "Mamu-A2*05:10"),
        ("Mamu-A*0511", "Mamu-A2*05:11"),
        ("Mamu-A*05:11", "Mamu-A2*05:11"),
        ("Mamu-A*1305", "Mamu-A3*13:05"),
        ("Mamu-A*13:05", "Mamu-A3*13:05"),
        ("Mamu-A*1306", "Mamu-A3*13:06"),
        ("Mamu-A*13:06", "Mamu-A3*13:06"),
    ],
)
def test_verified_mamu_renames_resolve_to_true_targets(raw, expected):
    assert parse(raw, use_allele_aliases=True).to_string() == expected


def test_corrupted_history_exclusions_are_audited_and_validate_record_names():
    audit = json.loads(
        (Path(__file__).parents[1] / "data-sources/allele-alias-audit.json").read_text()
    )
    assert len(audit["excluded_corrupted_history"]) == 78

    bad_record = generator.RegistryRecord(
        "Mamu", "NHP02223", "B*999:99", ("B*05",), "IPD-MHC-3.17.0.0.xml"
    )
    with pytest.raises(ValueError, match="Corrupted-history exclusion name mismatch for NHP02223"):
        generator.filter_corrupted_ipd_history([bad_record])
