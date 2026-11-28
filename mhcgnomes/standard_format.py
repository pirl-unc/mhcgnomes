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

from .allele import Allele
from .gene import Gene
from .species import Species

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
