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

from .allele import Allele
from .common import normalize_string
from .gene import Gene
from .registry_identity import get_registry_identities
from .species import Species, infer_species_from_prefix

_standard_allele_regex_str = (
    r"([a-zA-Z]+-)?"  # optional species
    r"([a-zA-Z]+\d?|\d{1,2})\*"  # gene, either e.g. "A1" or "88"
    r"(\d{2,3})"  # mandatory first digit field with between 2 and 3 digits
    r"(:\d{2,3})?"  # optional second allele field with up to 3 digits
    r"(:\d\d)?"  # optional third allele field
    r"(:\d\d)?"  # optional fourth allele field
    r"([a-zA-Z])?"  # optional annotation at the end of the allele
)
_standard_allele_regex = re.compile(_standard_allele_regex_str)


# NetMHCpan 4.1 uses HLA-A01:01 in its allele list and input examples.
# https://services.healthtech.dtu.dk/services/NetMHCpan-4.1/
_compact_hla = re.compile(r"(HLA)-([A-Z])([0-9]{2}:[0-9]{2,3})")
# The general parser already accepts Mamu-B16*01:01 (IPD-MHC NHP02513)
# and four-digit second fields such as HLA-A*02:1000 (IMGT/HLA HLA31495).
_explicit_numeric = re.compile(
    r"([A-Za-z]+)-([A-Za-z0-9]+)\*([0-9]{2,3}:[0-9]{2,4}(?::[0-9]{2}){0,2})"
)


def is_class1_allele_candidate(name: str) -> bool:
    """Exclude unsupported spellings before allocating cache entries."""
    return (
        type(name) is str
        and ":" in name
        and "-" in name
        and ("*" in name or _compact_hla.fullmatch(name) is not None)
    )


@lru_cache(maxsize=4096)
def standard_class1_gene(prefix: str, locus: str):
    """Resolve an explicit standard locus once, deferring special naming rules."""
    species = Species.get(prefix)
    if species is None or species.prefix != prefix or species.is_mouse or species.is_rat:
        return None
    if infer_species_from_prefix(f"{prefix}-{locus}*") != (species, prefix):
        return None
    gene = Gene.get(species, locus)
    if gene is None or not gene.is_class1 or gene.name.lower() != locus.lower():
        return None
    if species.gene_has_no_alleles(gene.name):
        return None
    # A known name can change spelling even when aliases are disabled.
    names = species._allele_gene_names(gene.name)
    known = tuple(species.known_alleles[n] for n in names if n in species.known_alleles)
    prefixes = tuple(normalize_string(n) + "*" for n in names)
    aliases = frozenset(
        key.partition("*")[2]
        for key in species.allele_aliases.normalized_keys()
        if key.startswith(prefixes)
    )
    return gene, Allele._get_min_first_field_width(gene), aliases, known


@lru_cache(maxsize=65536)
def standard_class1_allele(name: str, filtered: bool) -> Allele | None:
    """Share one unambiguous, already normalized allele across alias policies."""
    compact = "*" not in name
    pattern = _compact_hla if compact else _explicit_numeric
    match = pattern.fullmatch(name)
    if match is None:
        return None
    prefix, locus, fields = match.groups()
    # The tokenizer lowercases a filtered gene. The explicit-prefix
    # parser keeps the supplied case on Gene.raw_string.
    resolved = standard_class1_gene(prefix, locus.lower() if filtered else locus)
    if resolved is None:
        return None
    gene, width, aliases, known = resolved
    if compact:
        # Punctuation-blind lookups can turn B39:01 into serotype B3901.
        # Leave selection and singleton collapse to the ordinary parser.
        token = locus + fields
        species = gene.species
        if token in species.serotypes or token in species.haplotypes or token in species.supertypes:
            return None
    if (
        fields.index(":") < width
        or fields in aliases
        or get_registry_identities(name)
        or (known and any(fields in table for table in known))
    ):
        return None
    result = Allele(gene, fields.split(":"), raw_string=name, normalize_fields=False)
    result._set_field(result, "_species_source", "explicit")
    return result


def parse_standard_allele_format(
    seq: str,
    raw_string: str | None = None,
    default_species: str | Species | None = None,
    use_allele_aliases: bool = False,
):
    """
    Parse alleles which are in a standard format, such as::

        Species-Gene*001:01:01:01

    Between one and four allele fields are allowed and the number of digits
    must be 2 or 3 in the first two fields and exactly two in the last two
    fields. A single character annotation is allowed at the end.

    Parameters
    ----------
    seq : str
        Sequence to parse

    raw_string : str
        Raw string the sequence was derived from

    default_species : str, Species, or None
        If no species is provided in the sequence, should one be assumed?

    Returns
    -------
    Allele or None
    """
    match = _standard_allele_regex.fullmatch(seq)

    if not match:
        return None

    groups = match.groups()

    if len(groups) < 3:
        return None

    species_prefix, gene_name = groups[:2]

    if gene_name is None:
        return None

    if species_prefix is None:
        species = Species.get(default_species)
        # An assumed species cannot resolve a gene marked `context only`:
        # "N*01:01" names no species, and bare "N" is rodent haplotype
        # shorthand. The caller who writes "HLA-N*01:01", or passes
        # species=, gets it. See Species.gene_is_context_only and issue #113.
        if species is not None and species.gene_is_context_only(gene_name):
            return None
    elif len(species_prefix) >= 2 and species_prefix[-1] == "-":
        species = Species.get(species_prefix[:-1])
    else:
        return None

    if species is None:
        return None

    gene = Gene.get(species, gene_name)

    if gene is None:
        return None

    allele_fields = []
    for i, raw_allele_field in enumerate(groups[2:-1]):
        if raw_allele_field is None:
            break
        elif i == 0:
            allele_fields.append(raw_allele_field)
        else:
            # skip the initial ':' in all fields after first
            allele_fields.append(raw_allele_field[1:])

    if len(allele_fields) == 0:
        return None

    annotation = groups[-1]

    if annotation:
        annotations = [annotation.upper()]
    else:
        annotations = []

    if raw_string is None:
        raw_string = seq

    # Preserve written allele fields (e.g. "04" before width-3 padding to "004"
    # on Mamu-B) when alias resolution is enabled and an exact alias matches,
    # mirroring Parser.parse_allele_with_gene (#344).
    written_name = ":".join(allele_fields) + "".join(annotations)
    normalize_fields = not (
        use_allele_aliases
        and species.get_allele_alias(gene_name=gene.name, allele_name=written_name) is not None
    )

    return Allele.get_with_gene(
        gene,
        allele_fields,
        annotations=annotations,
        raw_string=raw_string,
        normalize_fields=normalize_fields,
    )
