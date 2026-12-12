"""Regression tests for #370 (Atlantic cod, gibel carp, chicken BL2*) and cartilaginous fish."""

import pytest

from mhcgnomes import Allele, Gene, Species, parse


def test_atlantic_cod_gamo_prefix_and_mhc_class_i_lineages():
    cod = Species.get("Gamo")
    assert cod is not None
    assert cod.name == "Gadus morhua"
    assert cod == Species.get("Gadus morhua")
    assert cod == Species.get("gamr")
    assert cod.is_descendant_of(Species.get("Actinopterygii sp."))

    for gene_name, expected_class in (
        ("UAA", "Ia"),
        ("UBA", "Ia"),
        ("UA", "I"),
        ("ZAA", "I"),
        ("SAA", "Ib"),
        ("LAA", "Ib"),
        ("PAA", "Ib"),
        ("B2M", "other"),
    ):
        res = parse(f"Gamo-{gene_name}", raise_on_error=True)
        assert isinstance(res, Gene)
        assert res.species == cod
        assert res.name == gene_name
        assert res.mhc_class == expected_class

    # Attested case variant Gamo-Paa (Dirscherl & Yoder 2015, PMID 26254596)
    paa = parse("Gamo-Paa", raise_on_error=True)
    assert paa.species == cod
    assert paa.name == "PAA"
    assert paa.mhc_class == "Ib"


def test_atlantic_cod_lacks_mhc_class_ii_genes():
    """Atlantic cod lost MHC class II and DM (Star et al., Nature 2011, PMID 21832995)."""
    cod = Species.get("Gadus morhua")
    assert cod is not None
    assert len(cod.class2_loci) == 0

    for absent_gene in ("DAA", "DAB", "DBA", "DBB", "DCA", "DCB", "DXA", "DXB", "DMA", "DMB"):
        assert cod.find_matching_gene_name(absent_gene) is None
        assert parse(f"Gamo-{absent_gene}", raise_on_error=False) is None
        assert parse(f"GaduMorh-{absent_gene}", raise_on_error=False) is None


def test_carassius_gibelio_class_ii_loci():
    """Carassius gibelio Cagi-DDA/DFA and paired chr B3 MHC-II loci (PMID 41459947)."""
    carp = Species.get("Cagi")
    assert carp is not None
    assert carp.name == "Carassius gibelio"
    assert Species.get("gibel carp") == carp

    for gene_name, expected_chain in (
        ("DDA", "alpha"),
        ("DDB", "beta"),
        ("DEA", "alpha"),
        ("DFA", "alpha"),
        ("DFB", "beta"),
        ("DGB", "beta"),
        ("DHA", "alpha"),
        ("DHB", "beta"),
    ):
        res = parse(f"Cagi-{gene_name}", raise_on_error=True)
        assert isinstance(res, Gene)
        assert res.species == carp
        assert res.name == gene_name
        assert res.mhc_class == "IIa"
        assert res.is_class2_alpha == (expected_chain == "alpha")
        assert res.is_class2_beta == (expected_chain == "beta")

    dda_allele = parse("Cagi-DDA*01:01", raise_on_error=True)
    assert isinstance(dda_allele, Allele)
    assert dda_allele.gene.name == "DDA"
    dfa_allele = parse("Cagi-DFA*01:01", raise_on_error=True)
    assert isinstance(dfa_allele, Allele)
    assert dfa_allele.gene.name == "DFA"


def test_chicken_bl1_and_bl2_shorthand_aliases():
    """Chicken BL1*/BL2* shorthand aliases (Halabi & Kaufman, PLoS Biol 2021, PMID 33901176)."""
    bl2 = parse("Gaga-BL2*02", raise_on_error=True)
    assert isinstance(bl2, Allele)
    assert bl2 == parse("Gaga-BLB2*02", raise_on_error=True)
    assert bl2.gene.name == "BLB2"
    assert bl2.mhc_class == "IIa"
    assert bl2.is_class2_beta

    bl2_two_field = parse("Gaga-BL2*02:01", raise_on_error=True)
    assert bl2_two_field == parse("Gaga-BLB2*02:01", raise_on_error=True)

    bl1 = parse("Gaga-BL1*02", raise_on_error=True)
    assert bl1 == parse("Gaga-BLB1*02", raise_on_error=True)


@pytest.mark.parametrize(
    "latin_name,expected_taxid,expected_prefix",
    [
        ("Scyliorhinus canicula", 7830, "ScylCani"),
        ("Scyliorhinus torazame", 75743, "ScylTora"),
        ("Callorhinchus milii", 7868, "CallMili"),
    ],
)
def test_cartilaginous_fish_species_taxonomy_and_mhc_genes(
    latin_name, expected_taxid, expected_prefix
):
    sp = Species.get(latin_name)
    assert sp is not None
    assert sp.name == latin_name
    assert sp.canonical_mhc_prefix == expected_prefix
    assert sp.ncbi_taxid == expected_taxid
    assert sp.clade == "shark_ray"
    assert sp.is_descendant_of(Species.get("Chondrichthyes sp."))
    assert Species.get_by_ncbi_taxid(expected_taxid) == sp

    uaa = parse(f"{expected_prefix}-UAA", raise_on_error=True)
    assert uaa.species == sp
    assert uaa.mhc_class == "Ia"

    dab = parse(f"{expected_prefix}-DAB", raise_on_error=True)
    assert dab.species == sp
    assert dab.mhc_class == "IIa"


def test_small_spotted_catshark_scca_prefix_and_allele():
    """Scca-DBB*06 attested in Almeida et al. (PMID 36882519, PMID 40164821)."""
    allele = parse("Scca-DBB*06", raise_on_error=True)
    assert isinstance(allele, Allele)
    assert allele.species.name == "Scyliorhinus canicula"
    assert allele.gene.name == "DBB"
    assert allele.mhc_class == "IIa"
    assert allele.is_class2_beta
