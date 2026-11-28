"""Regression tests ensuring candidate filters never bypass allele aliases (#344)."""

import pytest

from mhcgnomes import Allele, Parser, parse


@pytest.mark.parametrize(
    "raw,expected",
    [
        ("Mamu-B*01", "Mamu-B*001:01"),
        ("Mamu-B*03", "Mamu-B*003:01"),
        ("Mamu-B*04", "Mamu-B*004:01"),
        ("Mamu-B*08", "Mamu-B*008:01"),
        ("Mamu-B*17", "Mamu-B*017:01"),
        ("Mamu-B*20", "Mamu-B*068:06"),
        ("Mamu-B*26", "Mamu-B*057:05:01:01"),
        ("Mamu-B*39", "Mamu-B*039:01"),
        ("Mamu-B*40", "Mamu-B*015:04:01:01"),
        ("Mamu-B*52", "Mamu-B*052:01"),
        ("Mamu-B*66", "Mamu-B*066:01"),
        ("Mamu-A*01", "Mamu-A1*001:01"),
        ("Mamu-A*07", "Mamu-A1*007:01"),
        ("Mamu-A*01:02", "Mamu-A1*001:02"),
        ("Gaga-BF2*21:01", "Gaga-BF2*021:01:01"),
        ("BoLA-T2c", "BoLA-1*100:01"),
    ],
)
def test_class1_and_type_filters_preserve_allele_aliases(raw, expected):
    base = parse(raw, use_allele_aliases=True)
    assert base.to_string() == expected

    assert parse(raw, only_class1=True, use_allele_aliases=True) == base
    assert parse(raw, preferred_result_types=[Allele], use_allele_aliases=True) == base
    assert parse(raw, required_result_types=[Allele], use_allele_aliases=True) == base
    assert (
        parse(
            raw,
            only_class1=True,
            preferred_result_types=[Allele],
            required_result_types=[Allele],
            use_allele_aliases=True,
        )
        == base
    )
    assert parse(raw, only_class2=True, use_allele_aliases=True, raise_on_error=False) is None
    assert Parser(use_allele_aliases=True, verbose=True).parse(raw) == base


@pytest.mark.parametrize(
    "raw,expected",
    [
        ("Bubu-DQA*01:01", "Bubu-DQA*001:01"),
        ("Bogr-DQA1*01:01", "Bogr-DQA1*001:01"),
        ("Patr-DPB1*05", "Patr-DPB1*01:01"),
        ("HLA-DRB1*07:02", "HLA-DRB1*07:01:01:01"),
    ],
)
def test_class2_and_type_filters_preserve_allele_aliases(raw, expected):
    base = parse(raw, use_allele_aliases=True)
    assert base.to_string() == expected

    assert parse(raw, only_class2=True, use_allele_aliases=True) == base
    assert parse(raw, preferred_result_types=[Allele], use_allele_aliases=True) == base
    assert parse(raw, required_result_types=[Allele], use_allele_aliases=True) == base
    assert parse(raw, only_class1=True, use_allele_aliases=True, raise_on_error=False) is None


def test_default_species_and_unaliased_width3_behavior_unchanged():
    # Unprefixed with default_species also applies alias before width-3 padding
    assert parse("B*04", default_species="Mamu", use_allele_aliases=True).to_string() == (
        "Mamu-B*004:01"
    )
    # Without use_allele_aliases, width-3 padding still produces Mamu-B*004
    assert parse("Mamu-B*04", only_class1=True, use_allele_aliases=False).to_string() == (
        "Mamu-B*004"
    )
    # Modern 3-digit 1-field allele group is not promoted to 2-field
    assert parse("Mamu-B*004", only_class1=True, use_allele_aliases=True).to_string() == (
        "Mamu-B*004"
    )
    # Mutations stay attached when alias resolves via standard_format path
    mut = parse("Mamu-B*04 N80I mutant", only_class1=True, use_allele_aliases=True)
    assert mut.to_string() == "Mamu-B*004:01 N80I mutant"
    assert mut.is_mutant
