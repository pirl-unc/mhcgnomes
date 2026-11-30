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

from collections.abc import Sequence
from dataclasses import dataclass

from .allele import Allele
from .class2_locus import Class2Locus
from .gene import Gene
from .mhc_class_helpers import (
    is_valid_restriction,
    mhc_classes_overlap,
    restrict_alleles,
    restrict_genes,
)
from .pair import Pair
from .result_with_multiple_alleles import ResultWithMultipleAlleles
from .species import Species


@dataclass(eq=False, repr=False, frozen=True, init=False)
class Haplotype(ResultWithMultipleAlleles):
    """
    Represents a named MHC haplotype containing multiple alleles.

    A Haplotype is a collection of MHC alleles that are inherited together
    on a single chromosome. Common examples include mouse haplotypes like
    "H2-k" which define the complete set of MHC alleles for that strain.

    Haplotypes can be restricted by MHC class (I or II) or by a specific
    Class II locus (e.g., DR, DQ, DP).

    Parameters
    ----------
    species : Species
        The species this haplotype belongs to.
    name : str
        The haplotype name (e.g., "k", "d", "b" for mouse).
    alleles : Sequence[Allele]
        The alleles contained in this haplotype.
    class_restriction : str, optional
        MHC class restriction ("I" or "II").
    locus_restriction : Class2Locus, optional
        Specific Class II locus restriction.
    parent_haplotypes : Sequence[Haplotype], optional
        Parent haplotypes if this is derived from others.
    raw_string : str, optional
        The original unparsed string.

    Attributes
    ----------
    species : Species
        The species this haplotype belongs to.
    name : str
        The haplotype name.
    alleles : Sequence[Allele]
        The alleles in this haplotype.
    class_restriction : str or None
        MHC class restriction if any.
    locus_restriction : Class2Locus or None
        Class II locus restriction if any.

    Examples
    --------
    >>> from mhcgnomes import parse
    >>> hap = parse("H2-b")
    >>> hap.name
    'b'
    >>> hap.species.common_name
    'mouse'
    """

    class_restriction: str | None = None
    locus_restriction: Class2Locus | None = None
    parent_haplotypes: tuple["Haplotype", ...] | None = None
    # Loci this haplotype positively lacks, as against loci nobody typed. See
    # Parser.blank_locus_gene_name and issue #162. Deliberately not in
    # eq_field_names: a haplotype's identity is its species and name, which is
    # why `alleles` is not there either.
    absent_genes: tuple["Gene", ...] = ()

    def __init__(
        self,
        species: Species,
        name: str,
        alleles: Sequence[Allele],
        class_restriction: str | None = None,
        locus_restriction: Class2Locus | None = None,
        parent_haplotypes: Sequence["Haplotype"] | None = None,
        raw_string: str | None = None,
        absent_genes: Sequence["Gene"] | None = None,
    ):
        ResultWithMultipleAlleles.__init__(
            self, species=species, name=name, alleles=alleles, raw_string=raw_string
        )
        self._set_field(self, "class_restriction", class_restriction)
        self._set_field(self, "locus_restriction", locus_restriction)
        self._set_field(
            self,
            "parent_haplotypes",
            tuple(parent_haplotypes) if parent_haplotypes is not None else None,
        )
        self._set_field(self, "absent_genes", tuple(absent_genes or ()))

    @classmethod
    def str_field_names(cls):
        return ("species", "name", "num_alleles", "class_restriction", "locus_restriction")

    @classmethod
    def repr_field_names(cls):
        return ("species", "name", "alleles", "class_restriction", "locus_restriction")

    @classmethod
    def eq_field_names(cls):
        return ("species", "name", "class_restriction", "locus_restriction")

    @property
    def haplotype_name(self):
        return self.name

    @property
    def mhc_class(self):
        if self.class_restriction is not None:
            return self.class_restriction
        member_class = super().mhc_class
        if member_class is not None:
            return member_class
        if self.locus_restriction is not None:
            return self.locus_restriction.mhc_class
        return None

    def restrict_mhc_class(self, class_restriction, raise_on_error=True):
        if class_restriction is None:
            return self
        if self.class_restriction == class_restriction:
            return self
        if not is_valid_restriction(self.class_restriction, class_restriction) or (
            self.locus_restriction is not None
            and not mhc_classes_overlap(self.locus_restriction.mhc_class, class_restriction)
        ):
            if raise_on_error:
                raise ValueError(
                    f"Cannot restrict '{self.to_string()}' to class '{class_restriction}'"
                )
            else:
                return None
        restricted_alleles = restrict_alleles(self.alleles, class_restriction)
        return Haplotype(
            species=self.species,
            name=self.name,
            alleles=restricted_alleles,
            class_restriction=class_restriction,
            locus_restriction=self.locus_restriction,
            parent_haplotypes=self.parent_haplotypes,
            raw_string=self.raw_string,
            # Restricted by the same rule as the alleles beside them --
            # restrict_alleles, not is_valid_restriction, which answers a
            # different question and would have dropped SLA-3 ("Ia") from a
            # class I reading. Dropping the field here instead would be the
            # #137 failure: a rebuilt object quietly losing what its source
            # said.
            absent_genes=restrict_genes(self.absent_genes, class_restriction),
        )

    def restrict_class2_locus(self, class2_locus: Class2Locus, raise_on_error=True):
        if class2_locus is None:
            return self
        if not isinstance(class2_locus, Class2Locus):
            if raise_on_error:
                raise TypeError(f"Expected Class2Locus or None, got {type(class2_locus).__name__}")
            else:
                return None
        if self.locus_restriction == class2_locus:
            return self
        if self.locus_restriction is not None:
            if raise_on_error:
                raise ValueError(
                    f"Haplotype {self} already has locus restriction, cannot restrict to {class2_locus}"
                )
            else:
                return None
        if self.class_restriction and not mhc_classes_overlap(
            self.class_restriction, class2_locus.mhc_class
        ):
            if raise_on_error:
                raise ValueError(
                    f"Cannot restrict '{self.to_string()}' to {class2_locus.to_string()}"
                )
            return None
        valid_genes = set(class2_locus.genes)

        restricted_alleles = [allele for allele in self.alleles if allele.gene in valid_genes]
        return Haplotype(
            species=self.species,
            name=self.name,
            alleles=restricted_alleles,
            class_restriction=self.class_restriction,
            locus_restriction=class2_locus,
            parent_haplotypes=self.parent_haplotypes,
            raw_string=self.raw_string,
            # Same rule as the alleles beside them: keep only the loci this
            # restriction is about.
            absent_genes=[gene for gene in self.absent_genes if gene in valid_genes],
        )

    def collapse_if_possible(self):
        """
        If this haplotype contains a single allele or a single pair of
        class alleles for the same locus, return it. Otherwise return None.
        """
        allele = self.get_single_allele()
        if allele:
            return allele

        class2_pair = self.get_class2_pair()
        if class2_pair:
            return class2_pair
        return None

    def get_single_allele(self):
        if len(self.alleles) == 1:
            return self.alleles[0]
        return None

    def get_class2_pair(self):
        if self.locus_restriction is None:
            return None
        alpha_genes = self.locus_restriction.alpha_chain_genes
        beta_genes = self.locus_restriction.beta_chain_genes

        if len(alpha_genes) == 0 or len(beta_genes) == 0:
            return None
        alpha_alleles = [a for a in self.alleles if a.gene in alpha_genes]
        beta_alleles = [a for a in self.alleles if a.gene in beta_genes]
        if len(alpha_alleles) != 1 or len(beta_alleles) != 1:
            return None

        alpha = alpha_alleles[0]
        beta = beta_alleles[0]
        return Pair.get(alpha=alpha, beta=beta, raw_string=self.raw_string)

    def to_string(self, include_species=True, use_old_species_prefix=False):
        if self.locus_restriction:
            prefix = self.locus_restriction.to_string(
                include_species=include_species, use_old_species_prefix=use_old_species_prefix
            )
        else:
            prefix = self.species.to_string(
                include_species=include_species, use_old_species_prefix=use_old_species_prefix
            )

        if prefix:
            result = f"{prefix}-{self.name}"
        else:
            result = self.name

        if self.class_restriction:
            result += f" class {self.class_restriction}"

        return result

    def to_record(self):
        # TODO: Add a conservative haplotype record schema in a future release.
        # Keep the historical NotImplemented behavior for now so 3.0.0 preserves
        # previous public behavior aside from the documented immutability changes.
        return super().to_record()

    def compact_string(self, include_species=False, use_old_species_prefix=False):
        return self.to_string(
            include_species=include_species, use_old_species_prefix=use_old_species_prefix
        )
