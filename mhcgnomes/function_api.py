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
from functools import lru_cache

from .accessioned_allele import AccessionedAllele
from .allele import Allele
from .allele_without_gene import AlleleWithoutGene
from .ambiguous_alleles import AmbiguousAlleles
from .class2_locus import Class2Locus
from .common import cache
from .errors import ParseError
from .gene import Gene
from .gene_class_info import GeneClassInfo
from .haplotype import Haplotype
from .input_validation import validate_mhc_input
from .mhc_class import MhcClass
from .non_mhc_genes import NON_MHC_REGION_GENE_SYMBOLS, normalize_non_mhc_gene_name
from .pair import Pair
from .parser import (
    COLLAPSE_SINGLETON_HAPLOTYPES,
    COLLAPSE_SINGLETON_SEROTYPES,
    DEFAULT_SPECIES_PREFIX,
    GENE_SEPS,
    INFER_CLASS2_PAIRING,
    USE_ALLELE_ALIASES,
    Parser,
    normalize_result_types,
)
from .result import Result
from .result_with_multiple_alleles import ResultWithMultipleAlleles
from .serotype import Serotype
from .species import (
    Species,
    infer_species_from_context_only_prefix,
    prefix_is_derived_for,
    unambiguous_prefix_for,
)
from .standard_format import is_class1_allele_candidate, standard_class1_allele
from .supertype import Supertype


@cache
def cached_parser(
    use_allele_aliases: bool = USE_ALLELE_ALIASES,
    gene_seps=GENE_SEPS,
    collapse_singleton_haplotypes: bool = COLLAPSE_SINGLETON_HAPLOTYPES,
    collapse_singleton_serotypes: bool = COLLAPSE_SINGLETON_SEROTYPES,
    verbose: bool = False,
) -> Parser:
    """
    Get or create a cached Parser instance.

    Construct a Parser instance if this combination of arguments hasn't
    been used before, otherwise retrieve an existing parser from cache.

    Parameters
    ----------
    use_allele_aliases : bool
        Whether to use allele alias mappings for parsing.
    gene_seps : tuple of str
        Separator characters between gene name and allele fields.
    collapse_singleton_haplotypes : bool
        If a Haplotype contains only a single allele, return the allele
        instead of a haplotype.
    collapse_singleton_serotypes : bool
        If a Serotype contains only a single allele, return the allele
        instead of a serotype.
    verbose : bool
        Print intermediate parsing steps for debugging.

    Returns
    -------
    Parser
        A Parser instance configured with the given options.

    Examples
    --------
    >>> parser = cached_parser()
    >>> result = parser.parse("HLA-A*02:01")
    >>> result.gene_name
    'A'
    """
    return Parser(
        use_allele_aliases=use_allele_aliases,
        gene_seps=gene_seps,
        collapse_singleton_haplotypes=collapse_singleton_haplotypes,
        collapse_singleton_serotypes=collapse_singleton_serotypes,
        verbose=verbose,
    )


def reparse_result_for_species(
    parser: Parser,
    result: Result,
    expected_species: Species,
    infer_class2_pairing: bool,
    required_result_types,
    preferred_result_types,
    only_class1: bool,
    only_class2: bool,
    max_allele_fields,
):
    """Reparse an ancestor-taxon result under a requested descendant species.

    Parameters
    ----------
    parser : Parser
        Configured parser instance.
    result : Result
        Previously parsed non-Species result attached to an ancestor taxon.
    expected_species : Species
        Target descendant species to reparse under.
    infer_class2_pairing : bool
        Whether to infer canonical Class II alpha pairing.
    required_result_types : Sequence[type]
        Allowed result classes.
    preferred_result_types : Sequence[type]
        Preferred result classes.
    only_class1 : bool
        Restrict results to MHC Class I.
    only_class2 : bool
        Restrict results to MHC Class II.
    max_allele_fields : int or None
        Maximum allele fields to retain.

    Returns
    -------
    Result or None
        Reparsed result bound to ``expected_species`` with original
        ``raw_string`` and ``species_source`` preserved, or ``None`` if the
        conversion does not yield the same result type for ``expected_species``.
    """
    if type(result) is Species or not hasattr(result, "species"):
        return None

    speciesless_string = result.to_string(include_species=False)
    reparse_input = f"{expected_species.prefix}-{speciesless_string}"
    reparsed = parser.parse(
        reparse_input,
        default_species=expected_species,
        infer_class2_pairing=infer_class2_pairing,
        raise_on_error=False,
        required_result_types=required_result_types,
        preferred_result_types=preferred_result_types,
        only_class1=only_class1,
        only_class2=only_class2,
        max_allele_fields=max_allele_fields,
    )
    if reparsed is None or type(reparsed) is not type(result):
        return None
    if not hasattr(reparsed, "species") or reparsed.species != expected_species:
        return None
    copied = reparsed.copy(raw_string=result.raw_string)
    if result.species_source is not None:
        Result._set_field(copied, "_species_source", result.species_source)
    return copied


def reparse_with_context_only_prefix(
    parser: Parser,
    raw_string: str,
    expected_species: Species,
    infer_class2_pairing: bool,
    required_result_types,
    preferred_result_types,
    only_class1: bool,
    only_class2: bool,
    max_allele_fields,
):
    """Reparse an input whose leading prefix is context-only for ``expected_species``.

    Rewrites a contested or context-only species prefix (for example ``Orla-UBA``
    with ``expected_species=Species.get("Oryzias latipes")``) to the species'
    canonical prefix and parses it while preserving ``raw_string`` and
    ``species_source="explicit"``.

    Returns
    -------
    Result or None
        Reparsed result, or ``None`` if ``raw_string`` does not start with a
        context-only prefix attested for ``expected_species``.
    """
    inferred = infer_species_from_context_only_prefix(raw_string)
    if inferred is None:
        return None
    candidate_species, matched_prefix = inferred
    if expected_species not in candidate_species:
        return None
    rewritten = f"{expected_species.prefix}{raw_string[len(matched_prefix) :]}"
    reparsed = parser.parse(
        rewritten,
        default_species=expected_species,
        infer_class2_pairing=infer_class2_pairing,
        raise_on_error=False,
        required_result_types=required_result_types,
        preferred_result_types=preferred_result_types,
        only_class1=only_class1,
        only_class2=only_class2,
        max_allele_fields=max_allele_fields,
    )
    if reparsed is None:
        return None
    copied = reparsed.copy(raw_string=raw_string)
    Result._set_field(copied, "_species_source", "explicit")
    return copied


def reparse_context_only_gene(
    parser: Parser,
    raw_string: str,
    expected_species: Species,
    infer_class2_pairing: bool,
    required_result_types,
    preferred_result_types,
    only_class1: bool,
    only_class2: bool,
    max_allele_fields,
):
    """
    Rescue a gene which resolves only once the species is known.

    A gene marked `context only` stays out of species-less lookup, so bare "N"
    parses as the rat haplotype rather than the human class I fragment (see
    Species.gene_is_context_only). But `species=` is the strict form: the
    caller has named the species, so there is nothing left to guess, and the
    string is retried as the parser would have needed to see it -- "N" under
    Homo sapiens as "HLA-N". Mirrors reparse_with_context_only_prefix, which
    does the same for a contested species prefix. See issue #113.
    """
    gene_token = raw_string.split("*")[0].strip()
    if not gene_token:
        return None
    gene_name = expected_species.find_matching_gene_name(gene_token)
    if gene_name is None or not expected_species.gene_is_context_only(gene_name):
        return None
    reparsed = parser.parse(
        f"{expected_species.prefix}-{raw_string}",
        default_species=expected_species,
        infer_class2_pairing=infer_class2_pairing,
        raise_on_error=False,
        required_result_types=required_result_types,
        preferred_result_types=preferred_result_types,
        only_class1=only_class1,
        only_class2=only_class2,
        max_allele_fields=max_allele_fields,
    )
    if reparsed is None:
        return None
    copied = reparsed.copy(raw_string=raw_string)
    Result._set_field(copied, "_species_source", "default")
    return copied


def _format_species_options(species_objects, max_items=4):
    """Format up to ``max_items`` species Latin names for diagnostic messages."""
    names = [sp.name for sp in species_objects]
    shown = names[:max_items]
    if len(names) > max_items:
        shown.append(f"+{len(names) - max_items} more")
    return ", ".join(shown)


def _format_canonical_prefix_options(species_objects, max_items=4):
    """Format unambiguous prefix suggestions for each candidate species."""
    # unambiguous_prefix_for, not sp.prefix: "Chpi" is Chrysolophus pictus's
    # canonical prefix and is derivable by Klein's 2+2 rule from Chrysemys
    # picta too, so recommending it as the way out of a collision just moves
    # the collision to a shorter tier.
    shown = [f"{unambiguous_prefix_for(sp)} ({sp.name})" for sp in species_objects[:max_items]]
    if len(species_objects) > max_items:
        shown.append(f"+{len(species_objects) - max_items} more")
    return ", ".join(shown)


def _context_only_prefix_error_message(raw_string: str):
    """Build an explanatory error message when ``raw_string`` uses a contested prefix."""
    inferred = infer_species_from_context_only_prefix(raw_string)
    if inferred is None:
        return None

    candidate_species, matched_prefix = inferred
    candidate_species = list(candidate_species)
    canonical_options = _format_canonical_prefix_options(candidate_species)
    global_owner = Species.get(matched_prefix)

    if global_owner is not None:
        return (
            f"Prefix '{matched_prefix}' is also used in source data for "
            f"{_format_species_options(candidate_species)}. "
            f"Runtime keeps '{matched_prefix}' for '{global_owner.name}'. "
            f"Use species='<latin name>' or a collision-free canonical prefix such as "
            f"{canonical_options}."
        )

    # A contested form is not necessarily an attested one. "ChryPict" exists
    # only because the 4+4 rule derives it from two different binomials, and
    # nothing has ever published a ChryPict-* allele; saying "source-attested"
    # there asserts exactly the kind of thing AGENTS.md says not to invent.
    if all(prefix_is_derived_for(matched_prefix, sp.name) for sp in candidate_species):
        origin = (
            f"Prefix '{matched_prefix}' is derivable by the same naming rule from "
            f"{_format_species_options(candidate_species)}, so it names neither"
        )
    else:
        origin = (
            f"Prefix '{matched_prefix}' is source-attested for multiple species "
            f"({_format_species_options(candidate_species)}) and is not globally unique"
        )
    return (
        f"{origin}. Use species='<latin name>' or an unambiguous prefix such as "
        f"{canonical_options}."
    )


_LENIENT_GENE_SUFFIX_RULES = {
    "A-U": ("I", "alpha"),
    "BLB": ("IIa", "beta"),
    "DAA": ("IIa", "alpha"),
    "DAB": ("IIa", "beta"),
    "DMA": ("IIb", "alpha"),
    "DMB": ("IIb", "beta"),
    "DNB": ("IIa", "beta"),
    "DPA1": ("IIa", "alpha"),
    "DQB1": ("IIa", "beta"),
    "DRA": ("IIa", "alpha"),
    "DR-1": ("IIa", "alpha"),
    "DXB": ("IIa", "beta"),
    "E-S": ("I", "alpha"),
    "F10": ("I", "alpha"),
    "M": ("IIa", "alpha"),
    "M1": ("IIa", "beta"),
    "Q10": ("I", "alpha"),
    "Q9": ("I", "alpha"),
    "U": ("I", "alpha"),
    "UA": ("I", "alpha"),
    "UAA": ("I", "alpha"),
    "UB": ("I", "alpha"),
}

_LENIENT_GENE_SUFFIX_PATTERNS = (
    (re.compile(r"^DAB\d+$", re.IGNORECASE), ("IIa", "beta")),
    (re.compile(r"^DRB\d+(?:-\d+)?$", re.IGNORECASE), ("IIa", "beta")),
)


def chain_for_species_gene(species: Species, gene_name: str, mhc_class: str | None):
    """Return the MHC chain (``'alpha'``, ``'beta'``, or ``None``) for a gene.

    Parameters
    ----------
    species : Species
        Species owning ``gene_name``.
    gene_name : str
        Canonical gene name within ``species``.
    mhc_class : str or None
        MHC class string (e.g. ``"Ia"``, ``"IIa"``, ``"other"``).

    Returns
    -------
    str or None
        ``"alpha"`` for Class I genes, the ontology alpha/beta chain type for
        Class II genes, or ``None`` for non-MHC/unknown classes.
    """
    if mhc_class is None or mhc_class == "other":
        return None
    if mhc_class in {"I", "Ia", "Ib", "Ic", "Id"}:
        return "alpha"
    return species.class2_gene_name_to_chain_type.get(gene_name)


def build_gene_class_info_from_parsed(
    parsed: Result | None, raw_string: str
) -> GeneClassInfo | None:
    """Build a :class:`GeneClassInfo` summary from an already-parsed :class:`Result`.

    Parameters
    ----------
    parsed : Result or None
        Result returned by :func:`parse`.
    raw_string : str
        Original input string to attach to the returned :class:`GeneClassInfo`.

    Returns
    -------
    GeneClassInfo or None
        Structured species/gene/class/chain metadata, or ``None`` if ``parsed``
        carries no MHC class information (such as a bare :class:`Species` or
        unrestricted :class:`Haplotype`).
    """
    if parsed is None:
        return None

    if isinstance(parsed, Allele):
        gene_name = parsed.gene.name
        mhc_class = parsed.mhc_class
        return GeneClassInfo(
            species=parsed.species,
            gene_name=gene_name,
            mhc_class=mhc_class,
            chain=chain_for_species_gene(parsed.species, gene_name, mhc_class),
            non_mhc=mhc_class == "other",
            source="parsed_allele",
            raw_string=raw_string,
        )

    if isinstance(parsed, Gene):
        gene_name = parsed.name
        mhc_class = parsed.mhc_class
        return GeneClassInfo(
            species=parsed.species,
            gene_name=gene_name,
            mhc_class=mhc_class,
            chain=chain_for_species_gene(parsed.species, gene_name, mhc_class),
            non_mhc=mhc_class == "other",
            source="parsed_gene",
            raw_string=raw_string,
        )

    if isinstance(parsed, Class2Locus):
        return GeneClassInfo(
            species=parsed.species,
            gene_name=parsed.name,
            mhc_class=parsed.mhc_class,
            chain=None,
            non_mhc=False,
            source="parsed_locus",
            raw_string=raw_string,
        )

    if isinstance(parsed, Pair):
        return GeneClassInfo(
            species=parsed.species,
            gene_name=f"{parsed.alpha.gene_name}/{parsed.beta.gene_name}",
            mhc_class=parsed.mhc_class,
            chain=None,
            non_mhc=False,
            source="parsed_pair",
            raw_string=raw_string,
        )

    if isinstance(parsed, MhcClass):
        return GeneClassInfo(
            species=parsed.species,
            gene_name=None,
            mhc_class=parsed.mhc_class,
            chain=parsed.chain,
            non_mhc=parsed.mhc_class == "other",
            source="parsed_class",
            raw_string=raw_string,
        )

    if isinstance(parsed, AccessionedAllele):
        if parsed.gene is not None:
            gene_name = parsed.gene.name
            mhc_class = parsed.mhc_class
            return GeneClassInfo(
                species=parsed.species,
                gene_name=gene_name,
                mhc_class=mhc_class,
                chain=chain_for_species_gene(parsed.species, gene_name, mhc_class),
                non_mhc=mhc_class == "other",
                source="parsed_allele",
                raw_string=raw_string,
            )
        if parsed.has_mhc_class:
            return GeneClassInfo(
                species=parsed.species,
                gene_name=None,
                mhc_class=parsed.mhc_class,
                chain="alpha" if parsed.is_class1 else None,
                non_mhc=parsed.mhc_class == "other",
                source="parsed_allele",
                raw_string=raw_string,
            )
        return None

    if isinstance(parsed, AlleleWithoutGene) and parsed.has_mhc_class:
        return GeneClassInfo(
            species=parsed.species,
            gene_name=None,
            mhc_class=parsed.mhc_class,
            chain="alpha" if parsed.is_class1 else None,
            non_mhc=parsed.mhc_class == "other",
            source="parsed_allele",
            raw_string=raw_string,
        )

    if isinstance(parsed, ResultWithMultipleAlleles) and parsed.has_mhc_class:
        if isinstance(parsed, Serotype):
            source = "parsed_serotype"
        elif isinstance(parsed, Supertype):
            source = "parsed_supertype"
        elif isinstance(parsed, Haplotype):
            source = "parsed_haplotype"
        elif isinstance(parsed, AmbiguousAlleles):
            source = "parsed_ambiguous_alleles"
        else:
            source = "parsed_collection"
        if parsed.is_class2_alpha:
            chain = "alpha"
        elif parsed.is_class2_beta:
            chain = "beta"
        elif parsed.is_class1 and parsed.alleles:
            chain = "alpha"
        else:
            chain = None
        return GeneClassInfo(
            species=parsed.species,
            gene_name=parsed.gene_name,
            mhc_class=parsed.mhc_class,
            chain=chain,
            non_mhc=parsed.mhc_class == "other",
            source=source,
            raw_string=raw_string,
        )

    return None


def _strip_gene_token(candidate_gene_string: str):
    """Extract a single leading gene token before ``/``, ``*``, or ``#``."""
    candidate_gene_string = candidate_gene_string.strip()
    if not candidate_gene_string:
        return None
    if any(ch.isspace() for ch in candidate_gene_string):
        return None
    candidate_gene_string = candidate_gene_string.split("/", 1)[0]
    candidate_gene_string = candidate_gene_string.split("*", 1)[0]
    candidate_gene_string = candidate_gene_string.split("#", 1)[0]
    candidate_gene_string = candidate_gene_string.strip(" -_.:;")
    if not candidate_gene_string:
        return None
    return candidate_gene_string


def extract_species_and_gene_string(
    raw_string: str,
    parser: Parser,
    expected_species: Species | None,
):
    """Split ``raw_string`` into ``(species, remaining_gene_string, error_message)``.

    Resolves an explicit or context-only species prefix against ``expected_species``
    when provided, returning a descriptive error message if the prefix conflicts
    with ``expected_species`` or is globally ambiguous.

    Returns
    -------
    tuple[Species | None, str | None, str | None]
        ``(species, gene_string, error_message)`` where ``error_message`` is
        ``None`` on success.
    """
    explicit_species, remaining = parser.parse_species_from_prefix(raw_string)
    if explicit_species is not None:
        if expected_species is not None and explicit_species != expected_species:
            return (
                None,
                None,
                (
                    f"Input prefix selects species '{explicit_species.name}', "
                    f"not requested species '{expected_species.name}'."
                ),
            )
        return explicit_species if expected_species is None else expected_species, remaining, None

    inferred = infer_species_from_context_only_prefix(raw_string)
    if inferred is not None:
        candidate_species, matched_prefix = inferred
        if expected_species is None:
            return None, None, _context_only_prefix_error_message(raw_string)
        if expected_species not in candidate_species:
            return (
                None,
                None,
                (
                    f"Prefix '{matched_prefix}' is not source-attested for "
                    f"'{expected_species.name}'."
                ),
            )
        remaining = raw_string[len(matched_prefix) :]
        return expected_species, remaining, None

    if expected_species is not None:
        return expected_species, raw_string, None

    return None, raw_string, None


def _infer_gene_rule(gene_token: str):
    """Match ``gene_token`` against curated lenient MHC suffix rules."""
    normalized = normalize_non_mhc_gene_name(gene_token)
    if normalized in _LENIENT_GENE_SUFFIX_RULES:
        mhc_class, chain = _LENIENT_GENE_SUFFIX_RULES[normalized]
        return normalized, mhc_class, chain
    for regex, (mhc_class, chain) in _LENIENT_GENE_SUFFIX_PATTERNS:
        if regex.fullmatch(normalized):
            return normalized, mhc_class, chain
    return None


def build_gene_class_info_from_family(species: Species, gene_token: str, raw_string: str):
    """Build a :class:`GeneClassInfo` for an ontology-backed gene family name.

    Returns a :class:`GeneClassInfo` with ``source="ontology_family"`` when all
    members of the matched family share a single MHC class, or ``None`` otherwise.
    """
    family_name = species.find_matching_gene_family_name(gene_token)
    if family_name is None:
        return None

    member_names = species.get_gene_family_members(family_name)
    member_classes = {species.get_mhc_class_of_gene(member_name) for member_name in member_names}
    if len(member_classes) != 1:
        return None
    mhc_class = member_classes.pop()

    member_chains = {
        chain_for_species_gene(species, member_name, mhc_class) for member_name in member_names
    }
    chain = member_chains.pop() if len(member_chains) == 1 else None
    return GeneClassInfo(
        species=species,
        gene_name=family_name,
        mhc_class=mhc_class,
        chain=chain,
        non_mhc=mhc_class == "other",
        source="ontology_family",
        raw_string=raw_string,
    )


def build_gene_class_info_from_token(species: Species, gene_token: str, raw_string: str):
    """Classify a single species-scoped gene token into :class:`GeneClassInfo`.

    Checks canonical ontology genes, Class II loci, ontology gene families,
    known non-MHC region helper symbols, and curated lenient MHC suffix rules
    in priority order.

    Returns
    -------
    GeneClassInfo or None
        Inferred metadata with ``source`` indicating the matching step, or
        ``None`` when no rule matches.
    """
    canonical_gene_name = species.find_matching_gene_name(gene_token)
    if canonical_gene_name is not None:
        mhc_class = species.get_mhc_class_of_gene(canonical_gene_name)
        return GeneClassInfo(
            species=species,
            gene_name=canonical_gene_name,
            mhc_class=mhc_class,
            chain=chain_for_species_gene(species, canonical_gene_name, mhc_class),
            non_mhc=mhc_class == "other",
            source="canonical_gene",
            raw_string=raw_string,
        )

    locus = Class2Locus.get(species, gene_token)
    if locus is not None:
        return GeneClassInfo(
            species=species,
            gene_name=locus.name,
            mhc_class=locus.mhc_class,
            chain=None,
            non_mhc=False,
            source="canonical_locus",
            raw_string=raw_string,
        )

    family_info = build_gene_class_info_from_family(species, gene_token, raw_string)
    if family_info is not None:
        return family_info

    normalized = normalize_non_mhc_gene_name(gene_token)
    if normalized in NON_MHC_REGION_GENE_SYMBOLS:
        return GeneClassInfo(
            species=species,
            gene_name=normalized,
            mhc_class="other",
            chain=None,
            non_mhc=True,
            source="non_mhc_name",
            raw_string=raw_string,
        )

    inferred = _infer_gene_rule(gene_token)
    if inferred is not None:
        normalized_name, mhc_class, chain = inferred
        return GeneClassInfo(
            species=species,
            gene_name=normalized_name,
            mhc_class=mhc_class,
            chain=chain,
            non_mhc=False,
            source="heuristic_suffix",
            raw_string=raw_string,
        )

    return None


@lru_cache(maxsize=32768)
def standard_gene_class_info(name: str) -> GeneClassInfo | None:
    """Reuse the immutable classification for repeated explicit allele names."""
    parsed = standard_class1_allele(name, True)
    if parsed is None:
        return None
    return build_gene_class_info_from_parsed(parsed, name)


def parse_gene_class(
    raw_string: str,
    default_species=DEFAULT_SPECIES_PREFIX,
    species: str | None = None,
    raise_on_error: bool = True,
) -> GeneClassInfo | None:
    """
    Leniently infer the MHC class/chain for gene-like inputs.

    This function first attempts the normal strict parser. If that fails, it
    falls back to species-aware gene-token inference for source-backed suffixes
    such as ``F10`` or ``DR-1`` and for known non-MHC-region helper genes like
    ``CIITA`` or ``TAP1``. Exact ontology-backed family names such as ``TAP``
    can be classified without inventing a specific member gene.

    The fallback only runs when the species is known: either ``species`` was
    given or the string starts with a species prefix.

    Parameters
    ----------
    raw_string : str
        Allele, gene, locus, pair or class name to classify. Scalar missing
        values follow raise_on_error; other non-strings raise TypeError.
    default_species : str
        Species assumed by the strict parse when the string names none, as in
        :func:`parse`.
    species : str or None
        Strict species, as in :func:`parse`. Also lets the fallback run on a
        string without a species prefix.
    raise_on_error : bool
        Raise ParseError when nothing can be inferred. If False, return None
        instead.

    Returns
    -------
    GeneClassInfo or None
        The inferred species, gene name, MHC class and chain. ``source``
        records which step answered, e.g. "parsed_allele", "canonical_gene",
        "ontology_family", "non_mhc_name" or "heuristic_suffix". None when
        nothing could be inferred and raise_on_error is False.

    Raises
    ------
    ParseError
        If raise_on_error is True and ``species`` is unknown, the string's
        prefix contradicts ``species`` or is ambiguous, or no class can be
        inferred.
    ValueError
        If both ``species`` and a non-default ``default_species`` are given
        (raised by :func:`parse`, whatever raise_on_error is).

    Examples
    --------
    >>> info = parse_gene_class("HLA-A*02:01")
    >>> (info.gene_name, info.mhc_class, info.chain, info.source)
    ('A', 'Ia', 'alpha', 'parsed_allele')
    """
    if not validate_mhc_input(raw_string, raise_on_error=raise_on_error):
        return None

    if species is not None and default_species != DEFAULT_SPECIES_PREFIX:
        raise ValueError("Cannot specify both 'species' and 'default_species'")

    expected_species = Species.get(species) if species is not None else None
    if species is not None and expected_species is None:
        if raise_on_error:
            raise ParseError(f"Unknown species '{species}'")
        return None

    # A standard class I name has a single interpretation. Reuse the
    # filtered parse if available. The spelling of its nested gene is not
    # used by GeneClassInfo, which records the canonical name.
    if (
        is_class1_allele_candidate(raw_string)
        and species is None
        and default_species == DEFAULT_SPECIES_PREFIX
    ):
        info = standard_gene_class_info(raw_string)
        if info is not None:
            return info
    parsed = parse(
        raw_string,
        default_species=default_species,
        species=species,
        raise_on_error=False,
    )
    if parsed is not None:
        info = build_gene_class_info_from_parsed(parsed, raw_string)
        if info is not None:
            return info
        if raise_on_error:
            raise ParseError(f"Could not infer MHC class from '{raw_string}'")
        return None

    parser = cached_parser()
    inferred_species, candidate_gene_string, error_message = extract_species_and_gene_string(
        raw_string=raw_string,
        parser=parser,
        expected_species=expected_species,
    )
    if error_message is not None:
        if raise_on_error:
            raise ParseError(error_message)
        return None

    # Heuristic inference should only run when the caller supplied a strict
    # species or when the raw string carried an explicit species prefix.
    if inferred_species is None:
        if raise_on_error:
            raise ParseError(f"Could not infer MHC class from '{raw_string}'")
        return None

    candidate_gene_string = parser.strip_extra_chars(candidate_gene_string)
    gene_token = _strip_gene_token(candidate_gene_string)
    if gene_token is None:
        if raise_on_error:
            raise ParseError(f"Could not infer MHC class from '{raw_string}'")
        return None

    info = build_gene_class_info_from_token(inferred_species, gene_token, raw_string)
    if info is not None:
        return info

    if raise_on_error:
        raise ParseError(f"Could not infer MHC class from '{raw_string}'")
    return None


def infer_mhc_class(
    raw_string: str,
    default_species=DEFAULT_SPECIES_PREFIX,
    species: str | None = None,
) -> str | None:
    """
    Convenience wrapper around :func:`parse_gene_class` returning only the
    inferred MHC class string.

    Parameters
    ----------
    raw_string : str
        Allele, gene, locus, pair or class name to classify. Scalar missing
        inputs return None; other non-strings raise TypeError.
    default_species : str
        Species assumed when the string names none, as in :func:`parse`.
    species : str or None
        Strict species, as in :func:`parse`.

    Returns
    -------
    str or None
        The MHC class, e.g. "Ia", "IIa" or "other" for a non-MHC-region
        gene, or None when nothing can be inferred. Never raises ParseError.

    Raises
    ------
    TypeError
        If raw_string is neither a string nor a scalar missing value.
    ValueError
        If both ``species`` and a non-default ``default_species`` are given.

    Examples
    --------
    >>> infer_mhc_class("HLA-DRB1")
    'IIa'
    """
    result = parse_gene_class(
        raw_string,
        default_species=default_species,
        species=species,
        raise_on_error=False,
    )
    if result is None:
        return None
    return result.mhc_class


def _strict_species_constraint(species, default_species=DEFAULT_SPECIES_PREFIX, *, raise_on_error):
    """Resolve species= and reject conflicts with the lenient default_species option."""
    if species is None:
        return None
    if default_species != DEFAULT_SPECIES_PREFIX:
        raise ValueError("Cannot specify both 'species' and 'default_species'")
    expected = Species.get(species)
    if expected is None and raise_on_error:
        raise ParseError(f"Unknown species '{species}' passed to species= parameter")
    return expected


def parse(
    raw_string: str,
    default_species=DEFAULT_SPECIES_PREFIX,
    species: str | None = None,
    use_allele_aliases: bool = USE_ALLELE_ALIASES,
    infer_class2_pairing: bool = INFER_CLASS2_PAIRING,
    collapse_singleton_haplotypes: bool = COLLAPSE_SINGLETON_HAPLOTYPES,
    collapse_singleton_serotypes: bool = COLLAPSE_SINGLETON_SEROTYPES,
    max_allele_fields=None,
    required_result_types=None,
    preferred_result_types=None,
    only_class1: bool = False,
    only_class2: bool = False,
    verbose: bool = False,
    raise_on_error: bool = True,
    require_explicit_species: bool = False,
) -> Result | None:
    """
    Parse MHC alleles into a structured representation.

    Parameters
    ----------
    raw_string : str
       String corresponding to allele, locus, or other MHC-related name.
       None and scalar missing values (NaN, pandas.NA, NaT) follow
       raise_on_error. Other non-strings always raise TypeError.

    default_species : str
       By default, parse alleles like "A*02:01" as human but it's possible
       to change this to some other species.

    species : str or None
       Strict species constraint. If provided, the final parse result must have
       this species exactly. Unlike default_species, this does not allow the
       parser to fall back to a different species when the input is explicit
       or ambiguous. If a non-Species result is first parsed at a generic
       ancestor taxon, it may be reparsed for the requested descendant species
       when that conversion is valid.

    use_allele_aliases : bool

    infer_class2_pairing : bool
       If given only the alpha or beta chain of a Class II allele,
       try to infer the most likely pairing from population frequencies.

    collapse_singleton_haplotypes : bool
        If a Haplotype contains only a single allele or Class II allele pair,
        then return the allele instead of a haplotype.

    collapse_singleton_serotypes : bool
        If a Serotype contains only a single allele or Class II allele pair,
        then return the allele instead of a serotype.

    max_allele_fields : int
        If not None, restrict number of allele fields to given value.

    required_result_types : type or iterable of types
        Strict filter. Only return results of the given classes.

    preferred_result_types : type or iterable of types
        Prefer returning one of these classes when available.
        If none match, return the best non-preferred parse.

    only_class1 : bool
        Only return MHC Class I results

    only_class2 : bool
        Only return MHC Class II results

    verbose : bool
        Print intermediate parsing steps

    raise_on_error : bool
        Raise an exception if string can't be parsed. If False, return None
        instead.

    require_explicit_species : bool
        Only accept a result whose species the input actually named. When the
        species was inferred from a gene name, or came from default_species,
        treat the string as unparsed. Useful for validating curated data,
        where a confident but inferred species is worse than no answer.
        See Result.species_source and Result.species_from_input.

    Returns
    -------
    Result
        A parsed MHC object, which may be an Allele, AlleleWithoutGene, Gene,
        Species, Haplotype, Serotype, Supertype, Pair, Class2Locus, or MhcClass
        depending on the input string. Returns None if parsing fails and
        raise_on_error is False.

    Raises
    ------
    ParseError
        If the string cannot be parsed and raise_on_error is True.

    Examples
    --------
    >>> from mhcgnomes import parse
    >>> allele = parse("HLA-A*02:01")
    >>> allele.gene_name
    'A'
    >>> allele.allele_fields
    ('02', '01')
    >>> allele.to_string()
    'HLA-A*02:01'
    """
    if not validate_mhc_input(raw_string, raise_on_error=raise_on_error):
        return None

    preferred_result_types = normalize_result_types(preferred_result_types)
    required_result_types = normalize_result_types(required_result_types)
    if (
        is_class1_allele_candidate(raw_string)
        and species is None
        and default_species == DEFAULT_SPECIES_PREFIX
        and not verbose
        and not only_class2
        and not max_allele_fields
        and (not required_result_types or Allele in required_result_types)
    ):
        filtered = bool(preferred_result_types or required_result_types or only_class1)
        allele = standard_class1_allele(raw_string, filtered)
        if allele is not None:
            return allele

    parser = cached_parser(
        use_allele_aliases=use_allele_aliases,
        collapse_singleton_haplotypes=collapse_singleton_haplotypes,
        collapse_singleton_serotypes=collapse_singleton_serotypes,
        verbose=verbose,
    )

    expected_species = _strict_species_constraint(
        species, default_species, raise_on_error=raise_on_error
    )
    if species is not None and expected_species is None:
        return None
    effective_default = species if species is not None else default_species

    parser_error = None
    try:
        result = parser.parse(
            raw_string,
            default_species=effective_default,
            infer_class2_pairing=infer_class2_pairing,
            raise_on_error=raise_on_error,
            required_result_types=required_result_types,
            preferred_result_types=preferred_result_types,
            only_class1=only_class1,
            only_class2=only_class2,
            max_allele_fields=max_allele_fields,
            require_explicit_species=require_explicit_species,
        )
    except ParseError as error:
        parser_error = error
        result = None

    if species is not None and expected_species is not None:
        rescued = reparse_with_context_only_prefix(
            parser=parser,
            raw_string=raw_string,
            expected_species=expected_species,
            infer_class2_pairing=infer_class2_pairing,
            required_result_types=required_result_types,
            preferred_result_types=preferred_result_types,
            only_class1=only_class1,
            only_class2=only_class2,
            max_allele_fields=max_allele_fields,
        )
        if rescued is not None:
            result = rescued
            parser_error = None
        # Also when something else claimed the string: bare "N" parses as the
        # rat haplotype, so a caller who asked for Homo sapiens gets a species
        # mismatch rather than nothing at all. Skip when require_explicit_species
        # is True because a bare context-only gene carries no species prefix.
        if not require_explicit_species and (
            result is None or getattr(result, "species", None) != expected_species
        ):
            rescued = reparse_context_only_gene(
                parser=parser,
                raw_string=raw_string,
                expected_species=expected_species,
                infer_class2_pairing=infer_class2_pairing,
                required_result_types=required_result_types,
                preferred_result_types=preferred_result_types,
                only_class1=only_class1,
                only_class2=only_class2,
                max_allele_fields=max_allele_fields,
            )
            if rescued is not None:
                result = rescued
                parser_error = None

    if parser_error is not None:
        # Explain the contested prefix whether or not species= was supplied.
        # Before this, passing a species that is not one of the claimants
        # downgraded a specific diagnostic to a bare "Could not parse", so the
        # form failed quietly in exactly the case the caller was most explicit.
        maybe_context_message = _context_only_prefix_error_message(raw_string)
        if maybe_context_message is not None and species is not None:
            maybe_context_message += f" The requested species={species!r} is not one of them."
        if maybe_context_message is not None:
            raise ParseError(maybe_context_message) from parser_error
        raise parser_error

    # Strict species check: if species= was provided, the final result must
    # have that exact species.
    #
    # Rules:
    # - Species results: exact match only.
    # - Non-Species results with .species: allow ancestor→descendant conversion
    #   only when reparsing under the requested descendant species succeeds.
    # - Descendant→ancestor conversion is never allowed.
    # - Results without .species: always pass.
    if species is not None and result is not None:
        expected = expected_species
        if expected is None:
            # species= was provided but doesn't resolve to a known species.
            # This is always an error — we can't validate against an unknown species.
            if raise_on_error:
                raise ParseError(f"Unknown species '{species}' passed to species= parameter")
            return None
        else:
            if type(result) is Species:
                matches_expected = result == expected
            elif hasattr(result, "species"):
                result_species = result.species
                if result_species == expected:
                    matches_expected = True
                elif result_species.is_ancestor_of(expected):
                    converted = reparse_result_for_species(
                        parser=parser,
                        result=result,
                        expected_species=expected,
                        infer_class2_pairing=infer_class2_pairing,
                        required_result_types=required_result_types,
                        preferred_result_types=preferred_result_types,
                        only_class1=only_class1,
                        only_class2=only_class2,
                        max_allele_fields=max_allele_fields,
                    )
                    if converted is not None:
                        result = converted
                        matches_expected = True
                    else:
                        matches_expected = False
                else:
                    matches_expected = False
            else:
                matches_expected = True

            if not matches_expected:
                parsed_species = (
                    result.name
                    if type(result) is Species
                    else getattr(result.species, "name", None)
                )
                if raise_on_error:
                    raise ParseError(
                        f"Parsed species '{parsed_species}' does not match "
                        f"expected species '{expected.name}' for '{raw_string}'"
                    )
                return None

    return result
