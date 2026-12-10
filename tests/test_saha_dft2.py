"""
Parser support for Tasmanian devil (Sarcophilus harrisii) MHC class I names
from the DFT2 paper (Caldwell et al. 2018, eLife 7:e35314 / PMC6092122).

The paper uses a "SahaI*NN" shorthand where the number runs across multiple
class I loci (Saha-UA/UB/UC/UD). Table 1 assigns specific numbers to loci;
the rest are left unattributed. mhcgnomes routes paper names through a
curated alias table (see data/curated_allele_aliases.yaml) to either
locus-typed Alleles or AlleleWithoutGene values depending on paper
attribution.
"""

import pytest

from mhcgnomes import AlleleWithoutGene, AmbiguousAlleles, Pair, parse

from .common import eq_


@pytest.mark.parametrize(
    ("paper_name", "canonical"),
    [
        # Paper Table 1 explicit locus assignments
        ("SahaI*27", "Saha-UC*27"),
        ("SahaI*32", "Saha-UD*32"),
        ("SahaI*35", "Saha-UA*35"),
        ("SahaI*46", "Saha-UA*46"),
        ("SahaI*90", "Saha-UB*90"),
        # SahaI*27-1 is a single-substitution sibling of SahaI*27 at Saha-UC
        ("SahaI*27-1", "Saha-UC*27:01"),
        # The paper text uses en-dash (U+2013); folded to ASCII hyphen
        ("SahaI*27\u20131", "Saha-UC*27:01"),
        # Dashed species-gene form should resolve the same way
        ("Saha-I*27", "Saha-UC*27"),
        ("Saha-I*90", "Saha-UB*90"),
    ],
)
def test_assigned_sahai_names(paper_name, canonical):
    allele = parse(paper_name, use_allele_aliases=True)
    eq_(allele.to_string(), canonical)
    assert allele.is_allele_group is False


@pytest.mark.parametrize(
    "paper_name",
    ["SahaI*29", "SahaI*33", "SahaI*36", "SahaI*37", "SahaI*97"],
)
def test_unassigned_sahai_names_become_allele_without_gene(paper_name):
    # Paper Table 1 does not attribute these to a specific Saha locus, so
    # the curated alias table routes them to an AlleleWithoutGene carrying
    # just the numeric designator.
    result = parse(paper_name, use_allele_aliases=True)
    assert isinstance(result, AlleleWithoutGene), (
        f"{paper_name!r} should produce AlleleWithoutGene, got {type(result).__name__}"
    )
    expected_number = paper_name.split("*")[1]
    eq_(result.name, expected_number)
    eq_(result.species.mhc_prefix, "Saha")


def test_saha_loci_parse_as_genes():
    # UA and UD were previously absent from species.yaml; they should now
    # parse as first-class Saha genes alongside UB/UC/UK/UM.
    for locus in ("UA", "UB", "UC", "UD", "UK", "UM"):
        gene = parse(f"Saha-{locus}")
        eq_(gene.to_string(), f"Saha-{locus}")


def test_saha_uc_sub_allele_suffix():
    # The numeric "-N" sub-allele suffix (paper uses this for SahaI*27-1)
    # should parse as a two-field allele regardless of whether the alias
    # table is involved.
    allele = parse("Saha-UC*27-1")
    eq_(allele.to_string(), "Saha-UC*27:01")


def test_em_dash_normalizes_to_hyphen():
    # Em-dash (U+2014) should fold to ASCII hyphen in the same way as
    # en-dash (U+2013), so round-tripping unicode-normalized paper text
    # produces the same parse.
    allele = parse("Saha-UC*27\u20141")
    eq_(allele.to_string(), "Saha-UC*27:01")


@pytest.mark.parametrize(
    ("paper_name", "expected_numbers"),
    [
        # Caldwell Table 1 and its source-data FASTA use each slash label for
        # one observed exon-2 sequence with two historical candidate names.
        # The candidates are GenBank records, not IPD-MHC entries or a pair.
        ("SahaI*49/82", ("49", "82")),
        ("SahaI*74/88", ("74", "88")),
        ("Saha-I*49/82", ("49", "82")),
        ("Saha-I*74/88", ("74", "88")),
    ],
)
@pytest.mark.parametrize("use_allele_aliases", [False, True])
def test_slash_ambiguity_produces_two_alleles(paper_name, expected_numbers, use_allele_aliases):
    result = parse(paper_name, use_allele_aliases=use_allele_aliases)
    assert isinstance(result, AmbiguousAlleles), (
        f"{paper_name!r} should produce AmbiguousAlleles, got {type(result).__name__}"
    )
    assert not isinstance(result, Pair)
    eq_(result.num_alleles, 2)
    # alleles are sorted by value in ResultWithMultipleAlleles
    names = tuple(a.name for a in result.alleles)
    eq_(names, expected_numbers)
    for allele in result.alleles:
        assert isinstance(allele, AlleleWithoutGene)
        eq_(allele.species.mhc_prefix, "Saha")


def test_ambiguous_alleles_round_trip_string():
    result = parse("SahaI*74/88", use_allele_aliases=True)
    eq_(result.to_string(), "Saha-74/88")
    eq_(result.to_string(include_species=False), "74/88")
    reparsed = parse(result.to_string())
    assert isinstance(reparsed, AmbiguousAlleles)
    eq_(tuple(a.name for a in reparsed.alleles), ("74", "88"))


@pytest.mark.parametrize("use_allele_aliases", [False, True])
def test_unpublished_saha_numeric_slash_is_not_inferred_as_pair(use_allele_aliases):
    # The I token is Caldwell's class-I placeholder, not one chain of a
    # biological pair. Only the two source-attested combinations above are
    # promoted to AmbiguousAlleles; other combinations remain unresolved.
    result = parse(
        "SahaI*49/74",
        use_allele_aliases=use_allele_aliases,
        raise_on_error=False,
    )
    assert result is None


@pytest.mark.parametrize("use_allele_aliases", [False, True])
def test_saha_guard_does_not_change_class_ii_pair(use_allele_aliases):
    result = parse(
        "HLA-DPA1*01:03/DPB1*04:01",
        use_allele_aliases=use_allele_aliases,
    )
    assert isinstance(result, Pair)
    eq_(result.alpha.gene_name, "DPA1")
    eq_(result.beta.gene_name, "DPB1")


@pytest.mark.parametrize(
    "paper_name",
    ["SahaI*29", "SahaI*49", "SahaI*49/82", "SahaI*74/88"],
)
@pytest.mark.parametrize("use_allele_aliases", [False, True])
def test_class_i_context_preserved_without_locus(paper_name, use_allele_aliases):
    # The "I" placeholder gene carries class I context; alias resolution
    # should thread that into AlleleWithoutGene / AmbiguousAlleles so
    # downstream class-based filters continue to work.
    result = parse(paper_name, use_allele_aliases=use_allele_aliases)
    eq_(result.mhc_class, "I")
    assert result.is_class1
    if isinstance(result, AmbiguousAlleles):
        for allele in result.alleles:
            eq_(allele.mhc_class, "I")


@pytest.mark.parametrize(
    ("raw_name", "expected_gene", "expected_field"),
    [
        ("Saha-I*27", "I", "27"),
        ("Saha-I*32", "I", "32"),
        ("Saha-I*35", "I", "35"),
        ("Saha-I*46", "I", "46"),
        ("Saha-I*49", "I", "49"),
        ("Saha-I*74", "I", "74"),
        ("Saha-I*82", "I", "82"),
        ("Saha-I*88", "I", "88"),
        ("Saha-I*90", "I", "90"),
        ("Saha-I*UK", "I", "UK"),
        ("Saha-I*uk", "I", "UK"),
        ("Saha-UA*35", "UA", "35"),
        ("Saha-UA*46", "UA", "46"),
        ("Saha-UB*90", "UB", "90"),
        ("Saha-UC*27", "UC", "27"),
        ("Saha-UD*32", "UD", "32"),
    ],
)
def test_saha_single_field_known_alleles_are_exact_molecules(
    raw_name, expected_gene, expected_field
):
    """Gastaldello 2021 / Caldwell 2018 single-field SahaI* alleles resolve as known exact molecules (#364)."""
    from mhcgnomes import Allele, Species

    saha = Species.get("Saha")
    assert saha is not None
    assert saha.get_known_allele(expected_gene, expected_field) == (
        expected_gene,
        expected_field,
    )
    allele = parse(raw_name, use_allele_aliases=False)
    assert isinstance(allele, Allele)
    eq_(allele.gene_name, expected_gene)
    eq_(allele.allele_fields, (expected_field,))
    assert allele.is_allele_group is False


def test_unregistered_saha_single_field_numeric_name_stays_allele_group():
    """Unregistered single-field numeric Saha-I* numbers remain conservative allele groups (#364)."""
    from mhcgnomes import Allele, Species

    saha = Species.get("Saha")
    assert saha is not None
    assert saha.get_known_allele("I", "999") is None
    allele = parse("Saha-I*999", use_allele_aliases=False)
    assert isinstance(allele, Allele)
    assert allele.is_allele_group is True
