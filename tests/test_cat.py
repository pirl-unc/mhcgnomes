from mhcgnomes import Species, parse

from .common import eq_, ok_


def test_parse_FLA_E_18_01():
    s = "FLA-E*18:01"
    eq_(parse(s, verbose=True).to_string(), s)


def test_fla_feca_and_felis_catus_unify_on_domestic_cat():
    # Winkler et al. 1989 (PMID 2492667) & Okano et al. 2020 (PMC7375346) use
    # FLA-* for domestic cat (Felis catus); Yuhki & O'Brien 1997 (PMID 9058818)
    # uses Feca-* for the same species (#341).
    fla = parse("FLA-E*018:01")
    felis_catus = parse("FelisCatus-E*018:01")
    feca = parse("Feca-E*018:01")
    eq_(fla, felis_catus)
    eq_(fla, feca)
    eq_(fla.to_string(), "FLA-E*018:01")
    eq_(felis_catus.to_string(), "FLA-E*018:01")
    eq_(feca.to_string(), "FLA-E*018:01")
    eq_(fla.species.name, "Felis catus")
    eq_(fla.species.ncbi_taxid, 9685)
    ok_(fla.species.is_cat)
    ok_(Species.get("Felis sp.").is_cat)
    eq_(parse("Feca-DRB*01:01").to_string(), "FLA-DRB1*01:01")
    eq_(parse("FelisSp-E*003:01").to_string(), "FelisSp-E*003:01")
    eq_(parse("FelisSp-E*003:01", species="Felis catus").to_string(), "FLA-E*003:01")


def test_mamu_b04_alias_resolves_to_b004_01_not_off_by_one_null():
    # ENA U41826 (Boyson et al. 1996, PMID 8648109) is NHP02221 (Mamu-B*004:01:01:01),
    # overriding IPD-MHC's off-by-one NHP02222 (Mamu-B*005:01:01:01N) (#341).
    eq_(parse("Mamu-B*04").to_string(), "Mamu-B*004")
    eq_(parse("Mamu-B*04", use_allele_aliases=True).to_string(), "Mamu-B*004:01")
    eq_(parse("Mamu-B*004", use_allele_aliases=True).to_string(), "Mamu-B*004")
