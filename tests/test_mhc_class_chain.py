"""
Tests for MHC class + chain parsing (MHCIIB, MHCIIA, mhc2b, mhc1, etc.).

These are region labels meaning "class N [alpha/beta], unknown locus"
and should parse as MhcClass with an optional chain restriction,
NOT as Gene objects.
"""

from mhcgnomes import MhcClass, parse

from .common import eq_

# --- Class II beta forms ---


def test_mhciib_uppercase():
    r = parse("MHCIIB", default_species="Struthio camelus")
    assert isinstance(r, MhcClass)
    eq_(r.mhc_class, "II")
    eq_(r.chain, "beta")


def test_mhciib_lowercase():
    r = parse("mhciib", default_species="Struthio camelus")
    assert isinstance(r, MhcClass)
    eq_(r.chain, "beta")


def test_mhciib_mixed_case():
    r = parse("MhcIIB", default_species="Struthio camelus")
    assert isinstance(r, MhcClass)
    eq_(r.chain, "beta")


def test_mhc_dash_iib():
    r = parse("MHC-IIB", default_species="Struthio camelus")
    assert isinstance(r, MhcClass)
    eq_(r.chain, "beta")


def test_mhc2b():
    r = parse("mhc2b", default_species="Struthio camelus")
    assert isinstance(r, MhcClass)
    eq_(r.mhc_class, "II")
    eq_(r.chain, "beta")


# --- Class II alpha forms ---


def test_mhciia():
    r = parse("MHCIIA", default_species="Struthio camelus")
    assert isinstance(r, MhcClass)
    eq_(r.mhc_class, "II")
    eq_(r.chain, "alpha")


def test_mhc2a():
    r = parse("mhc2a", default_species="Struthio camelus")
    assert isinstance(r, MhcClass)
    eq_(r.chain, "alpha")


# --- Class I (no chain) ---


def test_mhc1():
    r = parse("mhc1", default_species="Struthio camelus")
    assert isinstance(r, MhcClass)
    eq_(r.mhc_class, "I")
    eq_(r.chain, None)


def test_mhci():
    r = parse("MHCI", default_species="Struthio camelus")
    assert isinstance(r, MhcClass)
    eq_(r.mhc_class, "I")
    eq_(r.chain, None)


def test_mhcii_no_chain():
    r = parse("MHCII", default_species="Struthio camelus")
    assert isinstance(r, MhcClass)
    eq_(r.mhc_class, "II")
    eq_(r.chain, None)


# --- Output ---


def test_mhciib_to_string_includes_chain():
    r = parse("MHCIIB", default_species="Struthio camelus")
    eq_(r.to_string(), "ostrich class II beta")
    eq_(r.to_string(include_species=False), "class II beta")


def test_mhciia_to_string():
    r = parse("MHCIIA", default_species="Homo sapiens")
    eq_(r.to_string(), "human class II alpha")


def test_mhc1_to_string_no_chain():
    r = parse("mhc1", default_species="Homo sapiens")
    eq_(r.to_string(), "human class I")


def test_mhciib_to_string_round_trips():
    original = parse("MHCIIB", default_species="Struthio camelus")
    reparsed = parse(original.to_string(), raise_on_error=True)
    assert reparsed == original


def test_hla_class_ii_beta_phrase_parses():
    r = parse("HLA class II beta", raise_on_error=True)
    assert isinstance(r, MhcClass)
    eq_(r.mhc_class, "II")
    eq_(r.chain, "beta")


def test_default_species_class_ii_alpha_phrase_parses():
    r = parse("class II alpha", default_species="Struthio camelus", raise_on_error=True)
    assert isinstance(r, MhcClass)
    eq_(r.species.name, "Struthio camelus")
    eq_(r.mhc_class, "II")
    eq_(r.chain, "alpha")


# --- to_record ---


def test_mhciib_to_record_includes_chain():
    r = parse("MHCIIB", default_species="Struthio camelus")
    record = r.to_record()
    eq_(record["mhc_class"], "II")
    eq_(record["chain"], "beta")


def test_mhci_to_record_no_chain():
    r = parse("MHCI", default_species="Homo sapiens")
    record = r.to_record()
    eq_(record["mhc_class"], "I")
    assert "chain" not in record


# --- species= works with MHCIIB ---


def test_mhciib_with_species_strict():
    r = parse("MHCIIB", species="Struthio camelus")
    assert isinstance(r, MhcClass)
    eq_(r.species.name, "Struthio camelus")


# --- Things that should NOT parse as MHC region labels ---


def test_bare_alpha_does_not_parse_as_mhc_region():
    """'alpha' alone should not become MhcClass."""
    r = parse("alpha", default_species="Homo sapiens", raise_on_error=False)
    assert not isinstance(r, MhcClass) or r is None


def test_bare_beta_does_not_parse_as_mhc_region():
    r = parse("beta", default_species="Homo sapiens", raise_on_error=False)
    assert not isinstance(r, MhcClass) or r is None


def test_mhciii_does_not_parse():
    """MHC class III is not a real adaptive immunity class."""
    r = parse("MHCIII", default_species="Homo sapiens", raise_on_error=False)
    assert r is None


def test_mhc3_does_not_parse():
    r = parse("mhc3", default_species="Homo sapiens", raise_on_error=False)
    assert r is None


def test_mhciic_does_not_parse():
    """MHCIIC — no 'C' chain exists."""
    r = parse("MHCIIC", default_species="Homo sapiens", raise_on_error=False)
    assert r is None


def test_class_iii_beta_phrase_does_not_parse():
    r = parse("HLA class III beta", raise_on_error=False)
    assert r is None


def test_every_printed_class_subtype_round_trips():
    from mhcgnomes.mhc_class_helpers import class1_subtypes, class2_subtypes
    from mhcgnomes.species import latin_name_to_species_object

    for species in latin_name_to_species_object.values():
        for subtype in class1_subtypes | class2_subtypes:
            result = MhcClass.get(species, subtype)
            assert parse(result.to_string()) == result


def test_explicit_class_ii_chain_restricts_gene_enumeration_and_predicates():
    all_genes = parse("HLA class II").genes()
    for chain in ("alpha", "beta"):
        result = parse(f"HLA class II {chain}")
        assert result.class2_chain_type == chain
        assert result.is_class2_alpha == (chain == "alpha")
        assert result.is_class2_beta == (chain == "beta")
        assert result.genes() == [gene for gene in all_genes if gene.class2_chain_type == chain]
        subtype = MhcClass.get("HLA", "IIa", chain=chain)
        assert parse(subtype.to_string()) == subtype
        assert subtype.genes() == [gene for gene in result.genes() if gene.mhc_class == "IIa"]


def test_subtype_text_respects_strict_species_and_candidate_filters():
    name = "human class IIb"
    assert parse(name, only_class1=True, raise_on_error=False) is None
    assert parse(name, species="mouse", raise_on_error=False) is None
    assert parse(name, only_class2=True, require_explicit_species=True) == MhcClass.get(
        "HLA", "IIb"
    )
    assert parse("MHCIIB") == MhcClass.get("HLA", "II", chain="beta")
    for malformed in ("class 1i", "class 11a", "class class-1", "HLA-B*07:02 class Ib"):
        assert parse(malformed, raise_on_error=False) is None


def test_trailing_chain_labels_must_agree_with_an_already_restricted_class():
    for name, chain in (
        ("HLA class II alpha", "alpha"),
        ("human class IIb beta", "beta"),
        ("MHCIIB", "beta"),
    ):
        opposite = "beta" if chain == "alpha" else "alpha"
        assert parse(f"{name} {opposite}", raise_on_error=False) is None
        assert parse(f"{name} {chain}") == parse(name)
