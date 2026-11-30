from collections import OrderedDict

import pytest

from mhcgnomes import (
    AccessionedAllele,
    Allele,
    Gene,
    Haplotype,
    MhcClass,
    Pair,
    Serotype,
    Supertype,
    parse,
)

ANNOTATION_FLAGS = (
    "annotation_null",
    "annotation_cytosolic",
    "annotation_secreted",
    "annotation_questionable",
    "annotation_low_expression",
    "annotation_aberrant_expression",
    "annotation_g_group",
    "annotation_p_group",
    "annotation_group",
    "annotation_pseudogene",
    "annotation_splice_variant",
)


def _annotation_values(result):
    return {flag: getattr(result, flag) for flag in ANNOTATION_FLAGS}


def _expected_annotation_values(*true_flags):
    return {flag: flag in true_flags for flag in ANNOTATION_FLAGS}


GOLDEN_PARSE_CASES = [
    {
        "id": "gene",
        "raw": "HLA-A",
        "expected_type": Gene,
        "expected_to_string": "HLA-A",
        "expected_compact": "A",
        "expected_record": OrderedDict(
            [
                ("species_prefix", "HLA"),
                ("species_latin_name", "Homo sapiens"),
                ("gene", "HLA-A"),
                ("mhc_class", "Ia"),
                ("mutations", ""),
                ("is_mutant", False),
                ("pseudogene_status", None),
                ("is_pseudogene", False),
            ]
        ),
        "expected_annotations": _expected_annotation_values(),
    },
    {
        "id": "class_i_allele",
        "raw": "HLA-A*02:01",
        "expected_type": Allele,
        "expected_to_string": "HLA-A*02:01",
        "expected_compact": "A0201",
        "expected_record": OrderedDict(
            [
                ("species_prefix", "HLA"),
                ("species_latin_name", "Homo sapiens"),
                ("gene", "HLA-A"),
                ("mhc_class", "Ia"),
                ("mutations", ""),
                ("is_mutant", False),
                ("pseudogene_status", None),
                ("is_pseudogene", False),
                ("allele", "HLA-A*02:01"),
                ("annotations", ()),
            ]
        ),
        "expected_annotations": _expected_annotation_values(),
    },
    {
        "id": "class_ii_pair",
        "raw": "HLA-DRA*01:02/DRB1*03:01",
        "expected_type": Pair,
        "expected_to_string": "HLA-DRA*01:02/DRB1*03:01",
        "expected_compact": "DRA0102-DRB1*0301",
        "expected_record": OrderedDict(
            [
                ("gene", "DRA/DRB1"),
                ("mhc_class", "IIa"),
                ("is_mutant", False),
                ("allele", "HLA-DRA*01:02/DRB1*03:01"),
            ]
        ),
        "expected_annotations": _expected_annotation_values(),
    },
    {
        "id": "mutant_allele",
        "raw": "HLA-A*02:01 N80I mutant",
        "expected_type": Allele,
        "expected_to_string": "HLA-A*02:01 N80I mutant",
        "expected_compact": "A0201 N80I mutant",
        "expected_record": OrderedDict(
            [
                ("species_prefix", "HLA"),
                ("species_latin_name", "Homo sapiens"),
                ("gene", "HLA-A"),
                ("mhc_class", "Ia"),
                ("mutations", "N80I"),
                ("is_mutant", True),
                ("pseudogene_status", None),
                ("is_pseudogene", False),
                ("allele", "HLA-A*02:01 N80I mutant"),
                ("annotations", ()),
            ]
        ),
        "expected_annotations": _expected_annotation_values(),
    },
    {
        "id": "pseudogene_allele",
        "raw": "Saoe-G*03:12ps",
        "expected_type": Allele,
        "expected_to_string": "Saoe-G*03:12Ps",
        "expected_compact": "G0312",
        "expected_record": OrderedDict(
            [
                ("species_prefix", "Saoe"),
                ("species_latin_name", "Saguinus oedipus"),
                ("gene", "Saoe-G"),
                ("mhc_class", "Ib"),
                ("mutations", ""),
                ("is_mutant", False),
                ("pseudogene_status", True),
                ("is_pseudogene", True),
                ("allele", "Saoe-G*03:12Ps"),
                ("annotations", ("Ps",)),
            ]
        ),
        "expected_annotations": _expected_annotation_values("annotation_pseudogene"),
    },
    {
        "id": "serotype",
        "raw": "A2",
        "expected_type": Serotype,
        "expected_to_string": "HLA-A2",
        "expected_compact": "A2",
        "expected_record": OrderedDict(
            [
                ("species_prefix", "HLA"),
                ("species_latin_name", "Homo sapiens"),
                ("serotype", "HLA-A2"),
            ]
        ),
        "expected_annotations": _expected_annotation_values(),
    },
    {
        "id": "haplotype",
        "raw": "H2-k haplotype",
        "expected_type": Haplotype,
        "expected_to_string": "H2-k",
        "expected_compact": "k",
        "expected_record_error": NotImplementedError,
        "expected_annotations": _expected_annotation_values(),
    },
    {
        "id": "supertype",
        "raw": "A2 supertype",
        "expected_type": Supertype,
        "expected_to_string": "HLA A02 supertype",
        "expected_compact": "A02",
        "expected_record": OrderedDict(
            [
                ("species_prefix", "HLA"),
                ("species_latin_name", "Homo sapiens"),
                ("supertype", "A02"),
                ("supertype_string", "HLA A02 supertype"),
                ("representative_allele", "HLA-A*02:01"),
            ]
        ),
        "expected_annotations": _expected_annotation_values(),
    },
    {
        "id": "mhc_class_chain",
        "raw": "HLA class II beta",
        "expected_type": MhcClass,
        "expected_to_string": "human class II beta",
        "expected_compact": "human class II beta",
        "expected_record": OrderedDict(
            [
                ("species_prefix", "HLA"),
                ("species_latin_name", "Homo sapiens"),
                ("mhc_class", "II"),
                ("chain", "beta"),
            ]
        ),
        "expected_annotations": _expected_annotation_values(),
    },
    {
        "id": "accessioned_allele_with_gene",
        "raw": "AnasPlatyrhynchos-UAA*uniprot:Q6I7L2",
        "expected_type": AccessionedAllele,
        "expected_to_string": "AnasPlatyrhynchos-UAA*uniprot:Q6I7L2",
        "expected_compact": "UAA*uniprot:Q6I7L2",
        "expected_record": OrderedDict(
            [
                ("species_prefix", "AnasPlatyrhynchos"),
                ("species_latin_name", "Anas platyrhynchos"),
                ("gene", "AnasPlatyrhynchos-UAA"),
                ("mhc_class", "Ia"),
                ("mutations", ""),
                ("is_mutant", False),
                ("pseudogene_status", None),
                ("is_pseudogene", False),
                ("allele", "AnasPlatyrhynchos-UAA*uniprot:Q6I7L2"),
                ("accession_source", "uniprot"),
                ("accession", "Q6I7L2"),
            ]
        ),
        "expected_annotations": _expected_annotation_values(),
    },
    {
        "id": "accessioned_allele_without_gene",
        "raw": "SarcophilusHarrisii-uniprot:G3V1L5 class I",
        "expected_type": AccessionedAllele,
        "expected_to_string": "Saha-classI*uniprot:G3V1L5",
        "expected_compact": "classI*uniprot:G3V1L5",
        "expected_record": OrderedDict(
            [
                ("species_prefix", "Saha"),
                ("species_latin_name", "Sarcophilus harrisii"),
                ("mhc_class", "I"),
                ("pseudogene_status", None),
                ("is_pseudogene", False),
                ("allele", "Saha-classI*uniprot:G3V1L5"),
                ("accession_source", "uniprot"),
                ("accession", "G3V1L5"),
            ]
        ),
        "expected_annotations": _expected_annotation_values(),
    },
]


@pytest.mark.parametrize(
    "case", GOLDEN_PARSE_CASES, ids=[case["id"] for case in GOLDEN_PARSE_CASES]
)
def test_golden_parser_output_contract(case):
    result = parse(case["raw"])

    assert type(result) is case["expected_type"]
    assert result.to_string() == case["expected_to_string"]
    assert result.compact_string() == case["expected_compact"]
    assert _annotation_values(result) == case["expected_annotations"]

    record_error = case.get("expected_record_error")
    if record_error is not None:
        with pytest.raises(record_error):
            result.to_record()
    else:
        assert result.to_record() == case["expected_record"]


@pytest.mark.parametrize(
    "case", GOLDEN_PARSE_CASES, ids=[case["id"] for case in GOLDEN_PARSE_CASES]
)
def test_cached_parse_identity_and_semantics_are_stable(case):
    first = parse(case["raw"])
    second = parse(case["raw"])

    assert first is second
    assert second == first
    assert hash(second) == hash(first)
    assert second.to_string() == first.to_string()
    assert second.to_dict() == first.to_dict()


@pytest.mark.parametrize(
    "case", GOLDEN_PARSE_CASES, ids=[case["id"] for case in GOLDEN_PARSE_CASES]
)
def test_copy_with_new_raw_string_preserves_semantics(case):
    original = parse(case["raw"])
    copied = original.copy(raw_string=f"copy:{case['raw']}")

    assert type(copied) is type(original)
    assert copied == original
    assert hash(copied) == hash(original)
    assert copied.to_string() == original.to_string()
    assert copied.to_dict() != original.to_dict()
    assert copied.raw_string == f"copy:{case['raw']}"


COPY_CHANGE_CASES = [
    pytest.param("HLA-A", lambda result: result.copy(name="B"), id="gene"),
    pytest.param(
        "HLA-A*02:01",
        lambda result: result.copy(allele_fields=("03", "01")),
        id="class_i_allele",
    ),
    pytest.param(
        "HLA-DRA*01:02/DRB1*03:01",
        lambda result: result.copy(beta=parse("HLA-DRB1*04:01", infer_class2_pairing=False)),
        id="class_ii_pair",
    ),
    pytest.param(
        "HLA-A*02:01 N80I mutant",
        lambda result: result.copy(mutations=()),
        id="mutant_allele",
    ),
    pytest.param(
        "Saoe-G*03:12ps",
        lambda result: result.copy(annotations=()),
        id="pseudogene_allele",
    ),
    pytest.param("A2", lambda result: result.copy(name="A3"), id="serotype"),
    pytest.param("H2-k haplotype", lambda result: result.copy(name="d"), id="haplotype"),
    pytest.param("A2 supertype", lambda result: result.copy(name="A03"), id="supertype"),
    pytest.param(
        "HLA class II beta",
        lambda result: result.copy(chain="alpha"),
        id="mhc_class_chain",
    ),
    pytest.param(
        "AnasPlatyrhynchos-UAA*uniprot:Q6I7L2",
        lambda result: result.copy(accession="P04439"),
        id="accessioned_allele_with_gene",
    ),
    pytest.param(
        "SarcophilusHarrisii*uniprot:G3V1L5 class I",
        lambda result: result.copy(mhc_class="II"),
        id="accessioned_allele_without_gene",
    ),
]


@pytest.mark.parametrize("raw, changer", COPY_CHANGE_CASES)
def test_copy_with_semantic_change_changes_equality(raw, changer):
    original = parse(raw)
    changed = changer(original)

    assert type(changed) is type(original)
    assert changed != original
    assert changed.to_dict() != original.to_dict()


@pytest.mark.parametrize(
    "case", GOLDEN_PARSE_CASES, ids=[case["id"] for case in GOLDEN_PARSE_CASES]
)
def test_serialization_parity_for_representative_results(case):
    original = parse(case["raw"])

    from_dict_result = type(original).from_dict(original.to_dict())
    from_tuple_result = type(original).from_tuple(original.to_tuple())

    assert type(from_dict_result) is type(original)
    assert type(from_tuple_result) is type(original)
    assert from_dict_result == original
    assert from_tuple_result == original
    assert from_dict_result.to_string() == original.to_string()
    assert from_tuple_result.to_string() == original.to_string()


@pytest.mark.parametrize(
    "name,chain_type",
    [
        ("HLA-DRB1*01:01", Allele),
        ("HLA-DRB1*uniprot:P01911", AccessionedAllele),
    ],
)
def test_type_filters_apply_to_inferred_pairs_and_written_chains(name, chain_type):
    opts = {"infer_class2_pairing": True}
    chain = parse(name)
    pair = parse(name, **opts)
    assert type(pair) is Pair
    assert parse(name, required_result_types=[chain_type], **opts) == chain
    assert parse(name, required_result_types=Pair, **opts) == pair
    assert parse(name, required_result_types=(chain_type, Pair), **opts) == pair
    assert parse(name, preferred_result_types=chain_type, **opts) == chain
    assert (
        parse(name, preferred_result_types=Pair, required_result_types=chain_type, **opts) == chain
    )
    assert parse(name, required_result_types=Pair, raise_on_error=False) is None


@pytest.mark.parametrize("name", ["HLA", "HLA class II", "HLA-DQ"])
def test_field_limit_preserves_fieldless_results(name):
    result = parse(name, max_allele_fields=2)
    assert result == parse(name)
    assert result.raw_string == parse(name).raw_string


@pytest.mark.parametrize("make_types", [set, frozenset, iter])
def test_inferred_pair_type_filters_accept_iterables(make_types):
    from mhcgnomes import Parser, dataframe_from_string_list

    name = "HLA-DRB1*01:01"
    for parse_one in (parse, Parser().parse):
        assert (
            type(
                parse_one(name, infer_class2_pairing=True, required_result_types=make_types([Pair]))
            )
            is Pair
        )
        assert (
            type(
                parse_one(
                    name, infer_class2_pairing=True, preferred_result_types=make_types([Allele])
                )
            )
            is Allele
        )
    rows = dataframe_from_string_list(
        [name, "HLA-A*02:01"],
        infer_class2_pairing=True,
        required_result_types=make_types([Pair]),
        raise_on_error=False,
    )
    assert rows["type"].tolist() == ["Pair", "ParseError"]
