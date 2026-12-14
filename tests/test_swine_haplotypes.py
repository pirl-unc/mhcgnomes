"""
Swine (SLA) haplotypes, and the guard that every curated haplotype keeps its
alleles.

The two SLA entries that existed before this wrote their members with the
species prefix -- "SLA-1*01:01" rather than "1*01:01" -- but the loader hands
the parser the string *after* the species. So both haplotypes resolved with an
empty allele list and printed a warning to stdout on every parse, and one of
them had the SLA-2 column filed under SLA-3.

Naming, from Reiner et al. 2024 (PMC10925748): the ISAG/IUIS-VIC committee
gives swine haplotypes their own prefix -- `Hp-` high resolution, `Lr-` low
resolution -- numbered <class I>.<class II>.

Allele composition from Table 2 ("Known haplotypes") of Baekbo et al. 2017,
https://www.ncbi.nlm.nih.gov/pmc/articles/PMC5472656/

https://github.com/pirl-unc/mhcgnomes/issues/143
"""

import io
from contextlib import redirect_stdout

import pytest

from mhcgnomes import Haplotype, parse
from mhcgnomes.data import haplotypes as raw_haplotypes
from mhcgnomes.parser import blank_locus_gene_name

from .common import eq_, ok_

# Every high-resolution class I (Hp-*.0) and class II (Hp-0.y) haplotype
# curated from Bækbo et al. 2017 (PMC5472656, Table 2), Gao et al. 2017
# (PMC5350106, Tables 2 & 3), Ando et al. 2022/2024 (PMC9563624 Table 1,
# PMC11242825 Table 2), and Kumar et al. 2026 (PMC13009383, Table 1).
SLA_HAPLOTYPES = {
    "Hp-1a.0": ["SLA-1*01:01", "SLA-2*01:01", "SLA-3*01:01"],
    "Hp-2.0": ["SLA-1*02:01", "SLA-1*07:01", "SLA-2*02:01"],  # plus SLA-3 blank
    "Hp-4a.0": ["SLA-1*04:01:01", "SLA-2*04:01", "SLA-3*04:01"],
    "Hp-4b.0": ["SLA-1*04:01", "SLA-2*04:02:01", "SLA-3*04:01"],
    "Hp-6.0": ["SLA-1*08:05", "SLA-2*05:04", "SLA-3*06:01"],
    "Hp-7.0": ["SLA-1*08:01", "SLA-2*05:02", "SLA-3*07:01:01"],
    "Hp-10.0": ["SLA-1*05:01", "SLA-2*03:02", "SLA-3*08:01"],
    "Hp-16.0": ["SLA-1*04:01", "SLA-2*09:01", "SLA-3*06:02"],
    "Hp-17.0": ["SLA-1*08:04", "SLA-2*06:03", "SLA-3*03:05"],
    "Hp-20.0": ["SLA-1*10:02", "SLA-2*11:01:02", "SLA-3*01:01"],
    "Hp-21.0": ["SLA-1*07:03", "SLA-2*05:05", "SLA-3*06:01"],
    "Hp-26a.0": ["SLA-1*08:08", "SLA-2*10:05", "SLA-3*05:02"],
    "Hp-26b.0": ["SLA-1*08:11", "SLA-2*10:06", "SLA-3*05:02"],
    "Hp-28.0": ["SLA-1*09:01", "SLA-1*15:01", "SLA-2*05:03", "SLA-3*07:01:02"],
    "Hp-31.0": ["SLA-1*15:02", "SLA-2*16:01", "SLA-3*07:01:02"],
    "Hp-32.0": ["SLA-1*07:02", "SLA-2*02:02", "SLA-3*04:02"],
    "Hp-35.0": ["SLA-1*12:01", "SLA-1*13:01", "SLA-2*10:01", "SLA-3*05:02"],
    "Hp-37.0": ["SLA-1*07:04", "SLA-2*09:05", "SLA-3*05:06"],
    "Hp-43.0": ["SLA-1*11:04", "SLA-2*04:02:02", "SLA-3*04:01"],
    "Hp-58.0": ["SLA-1*08:07", "SLA-2*09:03", "SLA-3*03:06"],
    "Hp-59.0": ["SLA-1*11:03", "SLA-2*16:02", "SLA-3*05:03"],
    "Hp-62.0": ["SLA-1*14:01", "SLA-2*06:02:01", "SLA-3*04:04"],
    "Hp-64.0": ["SLA-1*14:01", "SLA-2*10:04", "SLA-3*05:02"],
    "Hp-73.0": ["SLA-1*15:01", "SLA-2*02:02", "SLA-3*04:02"],
    # Complete 3-locus high-resolution class II haplotypes (Kumar et al. 2026
    # PMC13009383 Table 1; DRB1/DQB1 corroborated in PMC5350106 & PMC9563624).
    "Hp-0.02": ["SLA-DQA*02:01", "SLA-DQB1*02:01", "SLA-DRB1*02:01"],
    "Hp-0.05": ["SLA-DQA*02:02:02", "SLA-DQB1*02:01", "SLA-DRB1*05:01"],
    "Hp-0.11": ["SLA-DQA*03:01", "SLA-DQB1*04:02", "SLA-DRB1*09:01"],
    "Hp-0.13": ["SLA-DQA*02:04:02", "SLA-DQB1*03:03", "SLA-DRB1*04:03"],
    "Hp-0.15b": ["SLA-DQA*02:02:02", "SLA-DQB1*02:02", "SLA-DRB1*04:02"],
}


@pytest.mark.parametrize("name,allele_names", sorted(SLA_HAPLOTYPES.items()))
def test_swine_haplotype_carries_its_alleles(name, allele_names):
    result = parse(name, required_result_types=[Haplotype])
    # haplotypes.yaml is keyed by MHC prefix, and SLA belongs to the genus
    # node rather than to Sus scrofa -- which is why #143 reported "no Sus
    # scrofa entry at all" when the entry was there under SLA.
    eq_(result.species.prefix, "SLA")
    eq_(result.species.name, "Sus sp.")
    eq_(sorted(allele.to_string() for allele in result.alleles), sorted(allele_names))


@pytest.mark.parametrize("name", sorted(SLA_HAPLOTYPES))
def test_swine_haplotype_parses_with_and_without_the_species_prefix(name):
    # The Hp- prefix is the haplotype's own; SLA- is the gene and allele
    # prefix. Both spellings appear in print.
    eq_(parse(name).to_string(), f"SLA-{name}")
    eq_(parse(f"SLA-{name}").to_string(), f"SLA-{name}")


def test_hp_2_0_records_its_null_sla3_rather_than_omitting_it():
    """
    Table 2 gives SLA-3 as *null* for this haplotype. Since #162 that is data
    rather than a comment.
    """
    eq_([gene.to_string() for gene in parse("Hp-2.0").absent_genes], ["SLA-3"])


def test_hp_2_0_has_no_class3_allele():
    """
    Table 2 gives Hp-2.0 as SLA-1*0201/*0701, SLA-3 *null*, SLA-2*0201. The
    curated entry read SLA-3*02:01, which is the SLA-2 column misfiled a locus
    over. SLA-3*02:01 is a real allele, so nothing complained.
    """
    genes = {allele.gene.name for allele in parse("Hp-2.0").alleles}
    eq_(genes, {"1", "2"})
    ok_(parse("SLA-3*02:01") is not None, "SLA-3*02:01 exists; it just is not in this haplotype")


def test_undesignated_haplotype_spellings_do_not_resolve():
    # High-resolution class II (Hp-0.03), bare class I Hp-4.0 (curated are
    # Hp-4a.0 and Hp-4b.0), conflicting Hp-63.0, uncorroborated single-animal
    # Hp-75.0, and combined spellings without a curated entry stay None.
    for name in ["Hp-4.0", "Hp-1.1", "Hp-0.03", "Hp-63.0", "Hp-75.0", "SLA-1.1"]:
        eq_(parse(name, raise_on_error=False), None)


def test_zero_padded_hp_spellings_resolve_to_canonical_names():
    eq_(parse("Hp-01a.0").to_string(), "SLA-Hp-1a.0")
    eq_(parse("Hp-02.0").to_string(), "SLA-Hp-2.0")
    eq_(parse("Hp-04a.0").to_string(), "SLA-Hp-4a.0")
    eq_(parse("Hp-04b.0").to_string(), "SLA-Hp-4b.0")
    eq_(parse("SLA-Hp-06.0").to_string(), "SLA-Hp-6.0")
    eq_(parse("Hp-0.2").to_string(), "SLA-Hp-0.02")
    eq_(parse("SLA-Hp-0.5").to_string(), "SLA-Hp-0.05")


@pytest.mark.parametrize(
    "query,canonical,class1_half,class2_half",
    [
        ("Hp-10.11", "SLA-Hp-10.11", "Hp-10.0", "Hp-0.11"),
        ("SLA-Hp-10.11", "SLA-Hp-10.11", "Hp-10.0", "Hp-0.11"),
        ("Hp-31.13", "SLA-Hp-31.13", "Hp-31.0", "Hp-0.13"),
        ("Hp-1a.15b", "SLA-Hp-1a.15b", "Hp-1a.0", "Hp-0.15b"),
        ("Hp-01a.15b", "SLA-Hp-1a.15b", "Hp-1a.0", "Hp-0.15b"),
        ("Hp-58.2", "SLA-Hp-58.02", "Hp-58.0", "Hp-0.02"),
        ("Hp-58.02", "SLA-Hp-58.02", "Hp-58.0", "Hp-0.02"),
        ("Hp-04a.5", "SLA-Hp-4a.05", "Hp-4a.0", "Hp-0.05"),
        ("SLA-Hp-4b.5", "SLA-Hp-4b.05", "Hp-4b.0", "Hp-0.05"),
    ],
)
def test_combined_hp_haplotypes_compose_from_curated_halves(
    query, canonical, class1_half, class2_half
):
    result = parse(query, required_result_types=[Haplotype])
    eq_(result.to_string(), canonical)
    eq_(result.species.prefix, "SLA")
    eq_(result, parse(canonical, required_result_types=[Haplotype]))
    expected_alleles = sorted(SLA_HAPLOTYPES[class1_half] + SLA_HAPLOTYPES[class2_half])
    eq_(sorted(a.to_string() for a in result.alleles), expected_alleles)
    eq_(tuple(h.name for h in result.parent_haplotypes), (class1_half, class2_half))
    eq_(result.mhc_class, None)


def test_combined_hp_preserves_absent_genes_and_class_restrictions():
    combined = parse("Hp-2.05", required_result_types=[Haplotype])
    eq_(combined.to_string(), "SLA-Hp-2.05")
    eq_([g.to_string() for g in combined.absent_genes], ["SLA-3"])

    class1 = parse("Hp-2.05 class I", required_result_types=[Haplotype])
    eq_(sorted(a.to_string() for a in class1.alleles), sorted(SLA_HAPLOTYPES["Hp-2.0"]))
    eq_([g.to_string() for g in class1.absent_genes], ["SLA-3"])

    class2 = parse("Hp-2.05 class II", required_result_types=[Haplotype])
    eq_(sorted(a.to_string() for a in class2.alleles), sorted(SLA_HAPLOTYPES["Hp-0.05"]))
    eq_(class2.absent_genes, ())

    susc = parse("Hp-10.11", default_species="Sus scrofa")
    eq_(susc.to_string(), "Susc-Hp-10.11")
    eq_(len(susc.alleles), 6)

    eq_(
        parse("Hp-10.11", species="HLA", raise_on_error=False),
        None,
    )


@pytest.mark.parametrize(
    "bad",
    [
        "Hp-1.1",
        "Hp-1a.03",
        "Hp-63.02",
        "Hp-75.02",
        "Hp-0.0",
        "Hp-00.00",
        "Hp-004a.05",
        "Hp-4a.005",
    ],
)
def test_combined_hp_requires_both_curated_halves(bad):
    eq_(parse(bad, raise_on_error=False), None)


# ---------------------------------------------------------------------------
# The general form of the bug: a haplotype that quietly loses its alleles
# ---------------------------------------------------------------------------

ALL_HAPLOTYPES = sorted(
    (prefix, name, tuple(alleles))
    for prefix, entries in raw_haplotypes.items()
    for name, alleles in entries.items()
)


@pytest.mark.parametrize("prefix,name,allele_names", ALL_HAPLOTYPES)
def test_every_curated_haplotype_keeps_every_allele(prefix, name, allele_names):
    """
    A member allele the parser cannot read is dropped with a warning printed to
    stdout, which nothing reads and no test caught. The result is a Haplotype
    that claims a name and carries nothing.
    """
    # Ask for the haplotype reading specifically: "H2-d" is also the mouse D
    # gene and "RT1-b" also a rat class II locus, and those readings win.
    captured = io.StringIO()
    with redirect_stdout(captured):
        result = parse(f"{prefix}-{name}", required_result_types=[Haplotype], raise_on_error=False)
    ok_(result is not None, f"{prefix}-{name} has no haplotype reading")
    # A "<gene>*Blank" member is a locus the haplotype positively lacks, so it
    # lands in absent_genes rather than alleles (#162). It is still a member,
    # and still must not be dropped.
    blank_members = [m for m in allele_names if blank_locus_gene_name(m) is not None]
    expected_alleles = len(allele_names) - len(blank_members)
    eq_(
        len(result.alleles),
        expected_alleles,
        f"{prefix}-{name} kept {len(result.alleles)} of {expected_alleles} alleles"
        + (f"; parser said: {captured.getvalue().strip()}" if captured.getvalue() else ""),
    )
    eq_(
        len(result.absent_genes),
        len(blank_members),
        f"{prefix}-{name} kept {len(result.absent_genes)} of {len(blank_members)} blank loci",
    )
