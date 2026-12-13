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
from dataclasses import dataclass, field
from functools import cache
from types import MappingProxyType

from .allele_annotations import (
    _CELL_SURFACE_EXPRESSION_UNCERTAIN,
    _LOW_CELL_SURFACE_EXPRESSION,
    _NOT_ON_CELL_SURFACE,
    annotation_descriptions,
)
from .data import min_first_field_widths as _MIN_FIRST_FIELD_WIDTHS
from .data import single_field_alleles as _SINGLE_FIELD_ALLELES
from .gene import Gene
from .mutation import Mutation
from .result_with_gene import ResultWithGene
from .species import Species

# Default minimum digit width for allele fields
_DEFAULT_FIRST_FIELD_WIDTH = 2
_DEFAULT_FIELD_WIDTH = 2

# A field such as "15XX": a low-resolution type naming every allele in group
# 15, e.g. SLA-1*15XX (Hammer et al. 2021, PMC8362188; see haplotypes.yaml).
_ALLELE_GROUP_FIELD = re.compile(r"\d*xx", re.IGNORECASE)

# A single field that reads as an allele group: digits, optionally after
# IPD-MHC's "W" prefix (an allele not yet assigned to a locus).
_NUMERIC_FIELD = re.compile(r"[Ww]?\d+")


@cache
def single_field_allele_names():
    """Return a cached read-only index of historical complete one-field names.

    Keys are (scientific species name, canonical gene name); values are
    frozensets of field strings from the pinned single_field_alleles.yaml.
    Intended for naming classification/inspection, not current registry
    validation. Takes no arguments; unknown species/genes in the table are
    omitted. The returned mapping and values cannot be mutated.
    """
    index = {}
    for prefix, genes in _SINGLE_FIELD_ALLELES.items():
        species = Species.get(prefix)
        if species is None:
            continue
        for gene_name, fields in genes.items():
            gene = Gene.get(species, gene_name)
            if gene is not None:
                index[(species.name, gene.name)] = frozenset(fields)
    return MappingProxyType(index)


@dataclass(eq=False, repr=False, frozen=True, init=False)
class Allele(ResultWithGene):
    """
    Represents an MHC allele with gene and allele field information.

    An Allele specifies a unique protein amino acid sequence using notation
    like "HLA-A*02:01" or more generally: Species-Gene*Group:ProteinID

    Alleles can have annotations (e.g., "N" for null, "S" for secreted)
    and mutations (e.g., "N80I").

    Parameters
    ----------
    gene : Gene
        The gene this allele belongs to.
    allele_fields : Iterable[str]
        The allele field identifiers (e.g., ("02", "01") for A*02:01).
    annotations : Iterable[str], optional
        Functional annotations like "N" (null), "S" (secreted), etc.
    mutations : Iterable[Mutation], optional
        Any mutations from the reference sequence.
    raw_string : str, optional
        The original unparsed string.

    Attributes
    ----------
    gene : Gene
        The gene this allele belongs to.
    allele_fields : tuple of str
        The allele field identifiers.
    annotations : tuple of str
        Functional annotations.
    mutations : tuple of Mutation
        Any mutations from the reference sequence.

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

    allele_fields: tuple[str, ...] = field(default_factory=tuple)
    annotations: tuple[str, ...] = field(default_factory=tuple)
    mutations: tuple[Mutation, ...] = field(default_factory=tuple)

    def __init__(
        self,
        gene: Gene,
        allele_fields: Iterable[str],
        annotations: Iterable[str] = (),
        mutations: Iterable[Mutation] = (),
        raw_string=None,
        normalize_fields=True,
    ):
        if gene.is_mutant:
            gene_mutations = tuple(gene.mutations)
            gene = gene.copy_without_mutations()
        else:
            gene_mutations = ()
        ResultWithGene.__init__(self, gene=gene, raw_string=raw_string)
        allele_fields = tuple(allele_fields)
        if normalize_fields:
            allele_fields = Allele._normalize_fields(gene, allele_fields)
        self._set_field(self, "allele_fields", allele_fields)
        self._set_field(self, "annotations", tuple(annotations))
        self._set_field(self, "mutations", gene_mutations + tuple(mutations))

    @staticmethod
    def _get_min_first_field_width(gene):
        """Return the minimum digit width for the first allele field of this gene."""
        key = (gene.species.canonical_mhc_prefix, gene.name)
        return _MIN_FIRST_FIELD_WIDTHS.get(key, _DEFAULT_FIRST_FIELD_WIDTH)

    @staticmethod
    def _normalize_fields(gene, allele_fields):
        """
        Normalize allele field digit widths by zero-padding to the canonical
        minimum width for the gene.

        First field is padded to the gene-specific minimum (2 for most genes,
        3 for MICA/MICB, Mamu, etc.). Subsequent fields are padded to 2 digits.
        Non-digit fields (e.g., containing letters) are left unchanged.
        Fields wider than the minimum are never truncated.
        """
        if not allele_fields:
            return allele_fields
        min_first_width = Allele._get_min_first_field_width(gene)
        result = []
        for i, field_val in enumerate(allele_fields):
            if not field_val:
                result.append(field_val)
            elif field_val.lower() == "xx":
                # WMDA/NMDP XX low-resolution allele group code (Nunes et al.
                # 2011, Tissue Antigens 78:255, PMID 21929572; #301).
                result.append("XX")
            elif not field_val.isdigit():
                result.append(field_val)
            elif i == 0:
                result.append(field_val.zfill(min_first_width))
            else:
                result.append(field_val.zfill(_DEFAULT_FIELD_WIDTH))
        return tuple(result)

    def __hash__(self):
        return hash((self.gene, self.allele_fields, self.annotations, self.mutations))

    def __eq__(self, other):
        if type(other) is not Allele:
            return False
        return (
            self.gene == other.gene
            and self.allele_fields == other.allele_fields
            and self.annotations == other.annotations
            and self.mutations == other.mutations
        )

    @classmethod
    def tuple_field_names(cls):
        return ("gene", "allele_fields", "annotations", "mutations", "raw_string")

    @classmethod
    def str_field_names(cls):
        return (
            "gene",
            "allele_fields",
            "annotations",
            "mutations",
        )

    @classmethod
    def eq_field_names(cls):
        return (
            "gene",
            "allele_fields",
            "annotations",
            "mutations",
        )

    @property
    def num_allele_fields(self):
        return len(self.allele_fields)

    @property
    def is_allele_group(self):
        """
        Whether this written name has allele-group form.

        This is a naming classifier, not validation of registry membership, a
        fully specified molecule, a complete sequence, or normal expression.

        In IMGT/HLA and IPD-MHC nomenclature the first field of an allele name
        is the allele group (lineage) and the second names a specific protein,
        so HLA-A*02 and HLA-DRB1*04 are groups and HLA-A*02:01 is one allele.

        True when:

        - a field is a low-resolution group such as SLA-1*15XX, or
        - the name has a single numeric field (HLA-A*02, Mamu-A1*001), unless
          IMGT/HLA or IPD-MHC has a complete allele with that name
          (HLA-MICA*001, Papa-B*03; listed in single_field_alleles.yaml) or the
          gene-specific single-field allele is curated in known_alleles.yaml
          (e.g. Saha-I*35, Saha-UA*35).

        False for names with two or more fields, and for a single field that is
        not a number, such as the haplotype-letter names H2-K*b and RT1-A*a or
        a provisional name such as SLA-1*es11. G and P groups (HLA-A*02:01:01G,
        HLA-A*02:01P) are not allele groups in this sense: each fixes the
        peptide-binding domain, so this is False for them; see annotations.

        Old names are only recognized after alias resolution. With
        ``use_allele_aliases=True``, NetMHC's Mamu-A01 becomes
        an allele in the Mamu-A1*001:01 lineage and this is False. Without it the parse keeps
        Mamu-A*01, which reads as a one-field group name, so this is True.
        The same holds for old names the alias table does not cover, such as
        chicken haplotype-based names like Gaga-BF2*21 (#199). Unknown names can still parse; validate downstream requirements separately.

        Returns
        -------
        bool
        """
        fields = self.allele_fields
        if any(_ALLELE_GROUP_FIELD.fullmatch(field) for field in fields):
            return True
        if len(fields) != 1 or not _NUMERIC_FIELD.fullmatch(fields[0]):
            return False
        registry_names = single_field_allele_names().get((self.species.name, self.gene.name), ())
        if fields[0] in registry_names:
            return False
        return self.species.get_known_allele(self.gene.name, fields[0]) is None

    @property
    def name(self):
        return ":".join(self.allele_fields) + "".join(self.annotations)

    @property
    def registry_identities(self):
        """Matching records; an unambiguous source input selects its own record.

        Selection only applies while the complete unmutated name still matches.
        Partial historical names do not qualify. Structural Allele equality is
        unchanged; use registry_id for registry-record joins and deduplication.
        """
        from .registry_identity import get_registry_identities, get_registry_identity

        if self.mutations:
            return ()
        name = f"{self.species.canonical_mhc_prefix}-{self.to_string(include_species=False)}"
        candidates = get_registry_identities(name, include_aliases=False)
        if isinstance(self.raw_string, str):
            source = get_registry_identity(self.raw_string)
            if source in candidates:
                return (source,)
        return candidates

    def restrict_allele_fields(self, num_fields, drop_annotations=False, drop_mutations=False):
        new_fields = self.allele_fields[:num_fields]
        if drop_annotations:
            new_annotations = ()
        elif len(new_fields) < len(self.allele_fields):
            # Per IMGT/HLA nomenclature (https://hla.alleles.org/pages/p&g_groups/),
            # G groups require 3 fields (peptide-binding exons) and P groups
            # require 2 fields (peptide-binding protein domain). Truncating
            # below the required field count invalidates those group suffixes (#301).
            new_annotations = tuple(
                annot
                for annot in self.annotations
                if not (
                    (annot == "G" and len(new_fields) < 3) or (annot == "P" and len(new_fields) < 2)
                )
            )
        else:
            new_annotations = self.annotations
        new_mutations = () if drop_mutations else self.mutations
        if (
            new_fields == self.allele_fields
            and new_annotations == self.annotations
            and new_mutations == self.mutations
        ):
            return self
        return self.copy(
            allele_fields=new_fields,
            annotations=new_annotations,
            mutations=new_mutations,
        )

    @classmethod
    def split_allele_fields(cls, allele_fields):
        if isinstance(allele_fields, str):
            allele_fields = allele_fields.split(":")
        allele_fields = [str(s).strip() for s in allele_fields]
        allele_fields = [s for s in allele_fields if len(s) > 0]
        return tuple(allele_fields)

    @classmethod
    def get_with_gene(
        cls,
        gene: Gene,
        allele_fields: Iterable[str],
        annotations: Iterable[str] | None = None,
        mutations: Iterable[Mutation] | None = None,
        raw_string: str | None = None,
        normalize_fields=True,
    ):
        """
        Create an Allele from a Gene object and allele fields.

        Parameters
        ----------
        gene : Gene
            The gene this allele belongs to.
        allele_fields : Iterable[str]
            The allele field identifiers.
        annotations : Iterable[str], optional
            Functional annotations.
        mutations : Iterable[Mutation], optional
            Mutations from reference sequence.
        raw_string : str, optional
            Original unparsed string.
        normalize_fields : bool, default True
            If True, zero-pad allele fields to canonical minimum widths.

        Returns
        -------
        Allele or None
            The constructed Allele, or None if gene is None or no allele
            fields provided.
        """
        if gene is None:
            return None

        # A locus its own nomenclature authority gives no alleles cannot have
        # one built for it -- see Species.gene_has_no_alleles and issue #113.
        if gene.species is not None and gene.species.gene_has_no_alleles(gene.name):
            return None

        allele_fields = cls.split_allele_fields(allele_fields)

        if len(allele_fields) == 0:
            return None

        if annotations is None:
            annotations = ()

        if mutations is None:
            mutations = ()

        return Allele(
            gene=gene,
            allele_fields=allele_fields,
            annotations=annotations,
            mutations=mutations,
            raw_string=raw_string,
            normalize_fields=normalize_fields,
        )

    @classmethod
    def get(
        cls,
        species_prefix,
        gene_name,
        *allele_fields,
        annotation=None,
        mutations=None,
        raw_string=None,
        normalize_fields=True,
    ):
        """
        Create an Allele from species prefix, gene name, and allele fields.

        This is the primary factory method for creating Allele objects
        programmatically.

        Parameters
        ----------
        species_prefix : str
            Species prefix (e.g., "HLA" for human).
        gene_name : str
            Gene name (e.g., "A", "B", "DRB1").
        *allele_fields : str
            Variable number of allele field arguments, or a single
            colon-separated string.
        annotation : str, optional
            Single functional annotation.
        mutations : str or list, optional
            Mutations as string or list of Mutation objects.
        raw_string : str, optional
            Original unparsed string.
        normalize_fields : bool, default True
            If True, zero-pad allele fields to canonical minimum widths.

        Returns
        -------
        Allele or None
            The constructed Allele, or None if species/gene not found.

        Examples
        --------
        >>> allele = Allele.get("HLA", "A", "02", "01")
        >>> allele is not None
        True
        >>> allele.allele_fields
        ('02', '01')
        >>> Allele.get("HLA", "A", "02:01").allele_fields  # Also valid
        ('02', '01')
        """
        gene = Gene.get(species_prefix, gene_name)
        if not gene:
            return None

        if len(allele_fields) == 1:
            allele_fields = cls.split_allele_fields(allele_fields[0])

        if len(allele_fields) == 0:
            return None

        if annotation:
            annotations = [annotation]
        else:
            annotations = []

        if mutations is None:
            mutations = []

        elif type(mutations) is str:
            mutations = mutations.split()

        parsed_mutations = []
        for mut in mutations:
            if type(mut) is str:
                mut = Mutation.parse(mut, raise_on_error=False)
            if mut is None:
                return None
            if type(mut) is not Mutation:
                return None
            parsed_mutations.append(mut)
        return Allele.get_with_gene(
            gene=gene,
            allele_fields=allele_fields,
            annotations=annotations,
            mutations=parsed_mutations,
            raw_string=raw_string,
            normalize_fields=normalize_fields,
        )

    def to_string(
        self, include_species=True, use_old_species_prefix=False, include_annotations=True
    ):
        """
        Return allele strings like "HLA-A*02:01"
        """
        gene_str = self.gene.to_string(
            include_species=include_species, use_old_species_prefix=use_old_species_prefix
        )
        result = "{}*{}".format(gene_str, ":".join(self.allele_fields))
        if include_annotations:
            for annot in self.annotations:
                result += annot
        if self.is_mutant:
            result += f" {self.mutation_string()} mutant"
        return result

    def compact_string(
        self, include_species=False, use_old_species_prefix=False, include_annotations=False
    ):
        """
        Compact representation of a Allele, omits the "*" and ":"
        in allele names
            Normalized: HLA-A*02:01
            Compact: HLA-A0201
        """
        result = "{}{}{}".format(
            self.gene.compact_string(
                include_species=include_species, use_old_species_prefix=use_old_species_prefix
            ),
            "*" if self.gene_name[-1].isdigit() else "",
            "".join(self.allele_fields),
        )
        if include_annotations:
            for annot in self.annotations:
                result += annot
        if self.is_mutant:
            result += f" {self.mutation_string()} mutant"
        return result

    def copy_with_extra_mutations(self, mutations):
        new_mutations = tuple(self.mutations) + tuple(mutations)
        return self.copy(mutations=new_mutations, normalize_fields=False)

    @property
    def is_mutant(self):
        return len(self.mutations) > 0

    def mutation_string(self):
        return " ".join([mut.to_string() for mut in self.mutations])

    def to_record(self):
        """
        Returns dictionary with all fields of this allele,
        as well as its representations as a gene, allele group,
        and four digit allele.
        """
        d = self.gene.to_record()
        d["allele"] = self.to_string()
        d["annotations"] = self.annotations
        d["mutations"] = self.mutation_string()
        d["is_mutant"] = self.is_mutant
        d["pseudogene_status"] = self.pseudogene_status
        d["is_pseudogene"] = self.is_pseudogene
        if self.registry_identity is not None:
            d.update(self.registry_identity.to_record())
        elif self.registry_identities:
            d["registry_id_candidates"] = self.registry_id_candidates
        return d

    def _check_annotation(self, annotation):
        """
        Check if given annotation is in the annotation list.
        """
        return annotation in self.annotations

    @property
    def annotation_null(self):
        return self._check_annotation("N")

    @property
    def annotation_cytosolic(self):
        return self._check_annotation("C")

    @property
    def annotation_secreted(self):
        return self._check_annotation("S")

    @property
    def annotation_questionable(self):
        return self._check_annotation("Q")

    @property
    def annotation_low_expression(self):
        return self._check_annotation("L")

    @property
    def annotation_aberrant_expression(self):
        return self._check_annotation("A")

    @property
    def annotation_g_group(self):
        # G group: alleles with identical nucleotide sequence across the
        # exons encoding the peptide-binding domain (IMGT/HLA).
        return self._check_annotation("G")

    @property
    def annotation_p_group(self):
        # P group: alleles with identical protein sequence across the
        # peptide-binding domain (IMGT/HLA).
        return self._check_annotation("P")

    @property
    def annotation_group(self):
        # G or P group: alleles sharing identical peptide-binding domain
        # nucleotide (G) or protein (P) sequence (IMGT/HLA; #301).
        return self.annotation_g_group or self.annotation_p_group

    @property
    def annotation_descriptions(self):
        """
        What each of this allele's annotations means.

        Returns
        -------
        dict of str to str
            Each annotation in ``annotations``, in order, mapped to its entry
            in ``mhcgnomes.allele_annotations.annotation_descriptions``, e.g.
            ``{"L": "low cell-surface expression"}`` for HLA-A*24:02:01:02L.
            Empty when the name carries no annotation.
        """
        return {
            annotation: annotation_descriptions[annotation]
            for annotation in self.annotations
            if annotation in annotation_descriptions
        }

    @property
    def cell_surface_expression(self):
        """
        What the allele name says about expression on the cell surface.

        Callers deciding whether to accept an allele for a cell-surface
        question (binding prediction, for instance) can use this instead of
        choosing their own set of suffixes.

        Returns
        -------
        str or None
            ``"absent"`` for a null (N), secreted (S), cytoplasmic (C) or
            pseudogene allele, the last by a Ps suffix or by the gene's
            curated status; ``"uncertain"`` for aberrant (A) or questionable
            (Q) expression; ``"low"`` for low expression (L). When several
            apply, the first in that order wins. None when nothing in the name
            bears on expression, which is not a claim that expression is
            normal.
        """
        annotations = set(self.annotations)
        if annotations & _NOT_ON_CELL_SURFACE or self.is_pseudogene:
            return "absent"
        if annotations & _CELL_SURFACE_EXPRESSION_UNCERTAIN:
            return "uncertain"
        if annotations & _LOW_CELL_SURFACE_EXPRESSION:
            return "low"
        return None

    @property
    def annotation_pseudogene(self):
        # Ps is an explicit allele-name suffix and remains distinct from the
        # ontology's species-specific gene status.
        return self._check_annotation("Ps")

    @property
    def is_pseudogene(self):
        """Whether the gene or the explicitly annotated allele is a pseudogene."""
        return self.pseudogene_status is True

    @property
    def pseudogene_status(self):
        """Return combined explicit status, preserving unknown gene status as ``None``."""
        if self.annotation_pseudogene:
            return True
        return self.gene.pseudogene_status

    @property
    def annotation_splice_variant(self):
        # Sp: the allele is a splice variant (IPD-MHC NHP nomenclature)
        return self._check_annotation("Sp") or self._check_annotation("SV")
