from pathlib import Path

import pytest

from mhcgnomes import (
    Allele,
    Gene,
    ParseError,
    build_gene_class_info_from_parsed,
    parse,
    parse_gene_class,
)
from mhcgnomes.parser import Parser
from mhcgnomes.serotype import Serotype
from mhcgnomes.standard_format import standard_class1_allele


@pytest.mark.parametrize(
    ("name", "expected"),
    [
        ("HLA-A02:01", "HLA-A*02:01"),
        ("Patr-A0101", "Patr-A*01:01"),
        ("Mamu-A1:00101", "Mamu-A1*001:01"),
        ("SLA-1:0101", "SLA-1*01:01"),
        ("BoLA-1:00901", "BoLA-1*009:01"),
        ("DLA-8803401", "DLA-88*034:01"),
        ("Eqca-16:00101", "Eqca-16*001:01"),
        ("Gogo-B0101", "Gogo-B*01:01"),
    ],
)
def test_explicit_species_allele_fast_path_is_cross_species(monkeypatch, name, expected):
    parser = Parser()

    def fail_if_general_parser_runs(*args, **kwargs):
        raise AssertionError("eligible allele unexpectedly used the general parser")

    monkeypatch.setattr(parser, "parse_multiple_candidates", fail_if_general_parser_runs)

    result = parser.parse(name)

    assert result.to_string() == expected
    assert result.raw_string == name


@pytest.mark.parametrize(
    "name",
    [
        "A*02:01",
        "HLA-A2",
        "BoLA-HD6",
        "H-2-Db",
        "Gaga-B11",
        "Gaga-BF19",
        "BoLA-DRA-DRB31501",
        "HLA-DRA*01:01/DRB1*03:01",
        "Caja-PS*02:01",
    ],
)
def test_fast_path_defers_unprefixed_non_allele_and_complex_names(name):
    assert Parser().parse_explicit_species_allele_candidates(name) == []


def test_fast_path_preserves_ambiguous_candidates_for_result_type_filters():
    parser = Parser()

    assert type(parser.parse("HLA-B3901")) is Allele
    assert type(parser.parse("HLA-B3901", preferred_result_types=Serotype)) is Serotype
    assert type(parser.parse("HLA-B3901", required_result_types=Serotype)) is Serotype


@pytest.mark.parametrize(
    "parse_kwargs",
    [
        {"preferred_result_types": Allele},
        {"required_result_types": Allele},
        {"only_class1": True},
        {"only_class2": True, "raise_on_error": False},
    ],
)
def test_fast_path_defers_to_general_parser_for_candidate_filters(monkeypatch, parse_kwargs):
    parser = Parser()
    general_parser_calls = []
    parse_multiple_candidates = parser.parse_multiple_candidates

    def track_general_parser(*args, **kwargs):
        general_parser_calls.append((args, kwargs))
        return parse_multiple_candidates(*args, **kwargs)

    monkeypatch.setattr(parser, "parse_multiple_candidates", track_general_parser)

    parser.parse("HLA-B3901", **parse_kwargs)

    assert len(general_parser_calls) == 1


def test_fast_path_matches_general_parser_for_checked_in_netmhcpan_inventory():
    inventory_path = Path(__file__).parents[1] / "evaluation" / "netmhcpan-4.1-alleles.txt"
    with inventory_path.open() as inventory_file:
        names = [line.split("\t", 1)[0].strip() for line in inventory_file if line.strip()]

    fast_parser = Parser()
    general_parser = Parser()
    general_parser.parse_explicit_species_allele_candidates = lambda name: []

    fast_results = [fast_parser.parse(name) for name in names]
    general_results = [general_parser.parse(name) for name in names]

    assert len(names) == 11_114
    assert fast_results == general_results
    assert [result.to_string() for result in fast_results] == [
        result.to_string() for result in general_results
    ]


@pytest.mark.parametrize("aliases", [True, False])
@pytest.mark.parametrize("filtered", [True, False])
def test_scalar_standard_names_match_parser_with_and_without_filters(aliases, filtered):
    parser = Parser(use_allele_aliases=aliases)
    options = (
        {
            "only_class1": True,
            "required_result_types": [Allele, Gene],
            "preferred_result_types": [Allele],
        }
        if filtered
        else {}
    )
    # MHCflurry presentation 2.3.0 and boundary cases. Compare the public
    # scalar shortcut against the independent full Parser entry point.
    for name in (
        "HLA-A*01:01",
        "HLA-A*02:1000",
        "HLA-A02:01",
        "HLA-A02:172",
        "HLA-A02:01N",
        "HLA-C16:15",
        "HLA-G01:01",
        "HLA-DRB104:01",
        "HLA-A*01:01L",
        "HLA-C*16:15",
        "HLA-A*02:01:01:01",
        "Mamu-A1*001:01",
        "Mamu-B11L*01:02",
        "Mamu-B02Ps*01:01",
        "Mamu-B16*01:01",
        "BoLA-NC10*001:01",
        "Mamu-A2*05:05",
        "Mamu-F*02:01",
        "Mamu-B*08:01",
        "Mafa-B*140:01",
        "SLA-1*01:01",
        "BoLA-2*012:01",
        "HLA-B3901",
        "H-2-Db",
        "HLA-Z*01:01",
        "HLA-A*01:XX",
        "n/a",
        "???",
    ):
        expected = parser.parse(name, **options, raise_on_error=False)
        actual = parse(name, **options, use_allele_aliases=aliases, raise_on_error=False)
        assert type(actual) is type(expected)
        assert actual == expected
        if actual is None:
            with pytest.raises(ParseError):
                parse(name, **options, use_allele_aliases=aliases)
            continue
        assert actual.raw_string == expected.raw_string
        assert actual.to_string() == expected.to_string()
        assert actual.species_source == expected.species_source
        if isinstance(actual, Allele):
            assert actual.gene.raw_string == expected.gene.raw_string
            assert actual.annotations == expected.annotations
        if not aliases and not filtered:
            info = build_gene_class_info_from_parsed(expected, name)
            assert parse_gene_class(name).to_record() == info.to_record()


def test_unsupported_spellings_do_not_displace_standard_alleles():
    before = standard_class1_allele.cache_info()
    for name in ("HLA-B3901", "HLA-A02:01N", "Patr-A0101", "Mamu-A1:00101", "A*02:01", "HLA-A*02"):
        expected = Parser().parse(name)
        assert parse(name) == expected
        assert parse(name, only_class1=True) == expected
        assert parse_gene_class(name) == build_gene_class_info_from_parsed(expected, name)
    assert standard_class1_allele.cache_info() == before


@pytest.mark.parametrize("name", ["HLA-A02:01", "HLA-A*02:1000", "Mamu-B16*01:01"])
def test_repeated_class1_calls_reuse_results_without_losing_input_spelling(name):
    parsed = parse(name, only_class1=True)
    assert parsed is parse(name, use_allele_aliases=True, required_result_types=Allele)
    assert parsed.raw_string == name
    info = parse_gene_class(name)
    assert info is parse_gene_class(name)
    assert info.raw_string == name
    assert info.to_record() == build_gene_class_info_from_parsed(parsed, name).to_record()


@pytest.mark.parametrize(
    "name", ["HLA-B27:08", "HLA-B39:01", "HLA-B39:02", "HLA-B40:05", "HLA-B51:02", "HLA-B51:03"]
)
def test_compact_hla_serotypes_keep_candidate_selection_and_gene_spelling(name):
    assert isinstance(parse(name, preferred_result_types=Serotype), Serotype)
    assert parse(name, only_class1=True).gene.raw_string == "b"
    collapsed = parse(name, collapse_singleton_serotypes=True, preferred_result_types=Allele)
    assert isinstance(collapsed, Allele)
    assert collapsed.gene.raw_string == "B"
    assert collapsed.raw_string == name


def test_compact_hla_preserves_alias_and_filter_semantics():
    assert parse("HLA-C16:15").to_string() == "HLA-C*16:15"
    assert parse("HLA-C16:15", use_allele_aliases=True).to_string() == "HLA-C*16:201"
    assert parse("HLA-A02:01", max_allele_fields=1).allele_fields == ("02",)
    assert parse("HLA-A02:01", only_class2=True, raise_on_error=False) is None
    assert parse("HLA-A02:01", required_result_types=Gene, raise_on_error=False) is None
    assert parse_gene_class("HLA-A02:01").gene_name == "A"
    assert parse_gene_class("HLA-A02:01", species="mouse", raise_on_error=False) is None


def test_only_unambiguous_names_share_standard_alleles_across_alias_policies():
    name = "Mamu-A1*001:01"
    result = parse(name, only_class1=True, require_explicit_species=True)
    assert result is standard_class1_allele(name, True)
    assert result is parse(name, use_allele_aliases=True, required_result_types=Allele)
    assert result.species_source == "explicit"
    assert parse(name, species="human", raise_on_error=False) is None
    assert parse(name, only_class2=True, raise_on_error=False) is None
    assert parse(name, required_result_types=Gene, raise_on_error=False) is None
    assert parse(name, max_allele_fields=1).allele_fields == ("001",)
    for ambiguous in ("HLA-B3901", "HLA-C*16:15", "Mamu-F*02:01", "HLA-A*01:01L", "A*01:01"):
        assert standard_class1_allele(ambiguous, True) is None
    assert parse("HLA-C*16:15").to_string() == "HLA-C*16:15"
    assert parse("HLA-C*16:15", use_allele_aliases=True).to_string() == "HLA-C*16:201"
