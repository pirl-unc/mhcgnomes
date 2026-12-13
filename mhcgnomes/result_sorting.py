# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#       http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.

import re
from collections.abc import Iterable
from typing import Literal, overload

from .accessioned_allele import AccessionedAllele
from .allele import Allele
from .allele_without_gene import AlleleWithoutGene
from .class2_locus import Class2Locus
from .gene import Gene
from .haplotype import Haplotype
from .pair import Pair
from .result import Result
from .serotype import Serotype

# Pattern for serotype names that look like alleles (e.g., B3901, A2403, DR1403)
# These should have lower priority than actual allele interpretations
_ALLELE_LIKE_SEROTYPE_PATTERN = re.compile(r"^([ABC]\d{4,}|D[RPQO][AB]?\d{4,})$")


@overload
def pick_best_result(
    candidates: Iterable[Result], raise_on_error: Literal[True] = True
) -> Result: ...


@overload
def pick_best_result(
    candidates: Iterable[Result], raise_on_error: bool = True
) -> Result | None: ...


def pick_best_result(candidates: Iterable[Result], raise_on_error: bool = True) -> Result | None:
    sorted_candidates = sort_results(candidates)
    if len(sorted_candidates) == 0:
        if raise_on_error:
            raise ValueError("Expected at least one candidate ParseResult object")
        else:
            return None
    return sorted_candidates[0]


def sort_results(results: Iterable[Result]) -> list[Result]:
    results_list = results if isinstance(results, list) else list(results)
    if len(results_list) <= 1:
        return results_list
    return sorted(results_list, key=sort_key, reverse=True)


def _matches_exact_class2_locus_alias(result: Class2Locus) -> bool:
    """Return True when raw_string ends with an exact-case curated Class II locus alias."""
    raw = result.raw_string
    if not raw:
        return False
    gene_aliases = result.species.gene_aliases
    for alias_key, target in gene_aliases.items():
        if target != result.name:
            continue
        orig_alias = gene_aliases.original_key(alias_key)
        # NormalizingDictionary collapses hyphenated and unhyphenated keys
        # (e.g. "I-A" overwrites "IA" in gene_aliases.yaml), so check both the
        # stored spelling and its hyphen-stripped uppercase/exact-case form.
        variants = (orig_alias, orig_alias.replace("-", "")) if "-" in orig_alias else (orig_alias,)
        for variant in variants:
            if raw == variant or raw.endswith(f"-{variant}") or raw.endswith(f" {variant}"):
                return True
    return False


def _matches_exact_class2_locus_name(result: Class2Locus) -> bool:
    """Return True when raw_string ends with the exact-case canonical Class II locus name."""
    raw = result.raw_string
    if not raw:
        return False
    name = result.name
    return raw == name or (
        len(raw) > len(name) and raw.endswith(name) and raw[-len(name) - 1] in "- ._"
    )


def sort_key(result: Result):
    lower_raw_string = result.raw_string.lower() if result.raw_string else ""
    is_class2_locus = isinstance(result, Class2Locus)
    exact_class2_locus_alias = is_class2_locus and _matches_exact_class2_locus_alias(result)
    exact_class2_locus_name = is_class2_locus and _matches_exact_class2_locus_name(result)
    full_string_matches_raw_string = (
        result.to_string().lower() == lower_raw_string or exact_class2_locus_alias
    )
    compact_string_matches_raw_string = result.compact_string().lower() == lower_raw_string
    result_name = getattr(result, "name", None)
    if isinstance(result_name, str):
        # Mixed-case "Ab" in mouse H2 is I-A^b shorthand (e.g. H2/Ab or
        # parse("Ab", species="H2")), not an exact-case match to Gene("AB") (#375).
        is_case_mismatched_h2_ab_gene = (
            isinstance(result, Gene)
            and result.species_prefix == "H2"
            and result_name == "AB"
            and result.raw_string == "Ab"
        )
        name_matches_raw_string = (
            not is_case_mismatched_h2_ab_gene and lower_raw_string == result_name.lower()
        ) or exact_class2_locus_alias
    else:
        name_matches_raw_string = False
    is_class2_pair = isinstance(result, Pair)
    alpha_is_allele = isinstance(result, Pair) and type(result.alpha) is Allele
    alpha_is_valid = isinstance(result, Pair) and type(result.alpha) in {
        Allele,
        AccessionedAllele,
        AlleleWithoutGene,
        Gene,
    }
    beta_is_allele = isinstance(result, Pair) and type(result.beta) is Allele
    beta_is_valid = isinstance(result, Pair) and type(result.beta) in {
        Allele,
        AccessionedAllele,
        AlleleWithoutGene,
        Gene,
    }
    is_allele = isinstance(result, Allele)
    is_accessioned_allele = isinstance(result, AccessionedAllele)
    is_allele_without_gene = isinstance(result, AlleleWithoutGene)
    is_serotype = isinstance(result, Serotype)
    is_haplotype = isinstance(result, Haplotype)
    is_gene = isinstance(result, Gene)

    # Penalize serotypes that look like alleles (e.g., B3901, A2403)
    # These should have lower priority than actual allele interpretations
    is_allele_like_serotype = isinstance(result, Serotype) and bool(
        _ALLELE_LIKE_SEROTYPE_PATTERN.match(result.name)
    )

    if isinstance(result, Allele):
        num_allele_fields = result.num_allele_fields
    elif isinstance(result, Pair) and alpha_is_allele and beta_is_allele:
        num_allele_fields = max(result.alpha.num_allele_fields, result.beta.num_allele_fields)
    else:
        num_allele_fields = 0

    result_gene = getattr(result, "gene", None)
    if isinstance(result_gene, Gene):
        if result_gene.raw_string:
            raw_gene_name_matches_normalized = (
                result_gene.raw_string.lower() == result_gene.name.lower()
            )
            original_gene_seq_length = len(result_gene.raw_string)
        else:
            raw_gene_name_matches_normalized = False
            original_gene_seq_length = 0
    elif isinstance(result, Pair) and alpha_is_valid and beta_is_valid:
        chain_genes = [
            c.gene if hasattr(c, "gene") and c.gene is not None else c
            for c in (result.alpha, result.beta)
            if (hasattr(c, "gene") and c.gene is not None) or type(c) is Gene
        ]
        raw_gene_name_matches_normalized = bool(chain_genes) and all(
            bool(g.raw_string and g.raw_string.lower() == g.name.lower()) for g in chain_genes
        )
        original_gene_seq_length = sum(len(g.raw_string) for g in chain_genes if g.raw_string)
    elif isinstance(result, Gene):
        raw_gene_name_matches_normalized = lower_raw_string == result.name.lower()
        original_gene_seq_length = len(result.raw_string) if result.raw_string else 0
    else:
        raw_gene_name_matches_normalized = False
        original_gene_seq_length = 0

    if isinstance(result, Allele):
        allele_fields = result.allele_fields
    elif isinstance(result, Pair) and alpha_is_allele and beta_is_allele:
        allele_fields = result.alpha.allele_fields + result.beta.allele_fields
    else:
        allele_fields = ()

    if len(allele_fields) > 0:
        allele_fields_normal = True
        for x in allele_fields:
            if not x.isdigit() or all(c == "0" for c in x) or len(x) < 2 or len(x) > 4:
                allele_fields_normal = False
                break
    else:
        allele_fields_normal = False

    num_alleles_in_haplotype_or_serotype = 0
    if isinstance(result, (Serotype, Haplotype)):
        num_alleles_in_haplotype_or_serotype = len(result.alleles)

    is_populated_locus_restricted_haplotype = (
        isinstance(result, Haplotype)
        and result.locus_restriction is not None
        and bool(result.alleles)
    )

    return (
        # Penalize serotypes that look like alleles (B3901, A2403, etc.)
        # These should be lower priority than allele interpretations
        not is_allele_like_serotype,
        name_matches_raw_string,
        allele_fields_normal,
        # for Class II pairs, prefer Allele objects for alpha and beta
        # and then any of {AlleleWpithoutGene, Allele, Gene} where
        # genes play the role of mono-morphic alleles
        (is_class2_pair and alpha_is_allele and beta_is_allele),
        (is_class2_pair and alpha_is_valid and beta_is_valid),
        is_allele,
        is_accessioned_allele,
        # A populated, locus-restricted haplotype retains a designation that
        # a fallback gene match would discard (IAb -> AB, #253; H2-Ab -> H2-A-b, #375).
        # Its priority must not depend on optional singleton collapse producing a Pair.
        # Ordinary/empty haplotypes keep their existing priority below genes and serotypes.
        is_populated_locus_restricted_haplotype,
        full_string_matches_raw_string,
        compact_string_matches_raw_string,
        is_gene,
        raw_gene_name_matches_normalized,
        num_allele_fields,
        original_gene_seq_length,
        is_serotype,
        # An exact-case curated Class II locus name or alias (e.g. RT1-B, RT1-D,
        # H2-A, H2-I-A / H2-IA) outranks a case-folded haplotype collision
        # (RT1-b, RT1-d, H2-a, H2-ia), while lowercase RT1-b / H2-a / H2-ia
        # still resolve to the populated Haplotype (#303).
        (exact_class2_locus_alias or exact_class2_locus_name),
        # Haplotypes with defined alleles (e.g. H2-a with 9 alleles) outrank
        # Class II loci, but Class II loci outrank empty haplotypes
        # (e.g. RT1-B as Class2Locus beats RT1-b as Haplotype with 0 alleles)
        (is_haplotype and num_alleles_in_haplotype_or_serotype > 0),
        is_class2_locus,
        is_haplotype,
        is_allele_without_gene,
        num_alleles_in_haplotype_or_serotype,
        result.raw_string is not None,
        # make sure the ordering is stable by sorting on string
        # representation, even if it's semantically meaningful
        str(result),
    )
