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
from dataclasses import dataclass, field
from typing import Any

from .common import unique
from .gene import Gene
from .mhc_class_helpers import common_mhc_class, is_class1, is_class2
from .result_with_species import ResultWithSpecies
from .species import Species


@dataclass(eq=False, repr=False, frozen=True, init=False)
class ResultWithMultipleAlleles(ResultWithSpecies):
    name: str = ""
    alleles: tuple[Any, ...] = field(default_factory=tuple)
    genes: tuple[Gene, ...] = field(default_factory=tuple)

    def __init__(
        self,
        species: Species,
        name: str,
        alleles: Sequence[ResultWithSpecies],
        raw_string: str | None = None,
    ):
        ResultWithSpecies.__init__(self, species=species, raw_string=raw_string)
        sorted_alleles = tuple(sorted(alleles))
        self._set_field(self, "name", name)
        self._set_field(self, "alleles", sorted_alleles)

        genes = []
        for allele in sorted_alleles:
            # monomorphic alleles sometimes represented just by the gene name
            if type(allele) is Gene:
                genes.append(allele)
            elif getattr(allele, "has_gene", False):
                allele_gene = getattr(allele, "gene", None)
                if allele_gene is not None:
                    genes.append(allele_gene)
        unique_genes = tuple(unique(genes))
        self._set_field(self, "genes", unique_genes)
        inferred_species = unique([gene.species for gene in unique_genes])

        if len(inferred_species) == 1:
            inferred_species = inferred_species[0]
            if inferred_species != species:
                raise ValueError(
                    f"Species inferred from given alleles ({inferred_species}) is different from {species}"
                )
        elif len(inferred_species) > 1:
            raise ValueError(
                f"{self.__class__.__name__} '{name}' cannot span genes from multiple species: {inferred_species}"
            )

    @classmethod
    def str_field_names(cls):
        return ("species", "name", "num_alleles")

    @classmethod
    def repr_field_names(cls):
        return ("species", "name", "alleles")

    @classmethod
    def eq_field_names(cls):
        return ("species", "name")

    @property
    def num_alleles(self):
        return len(self.alleles)

    @property
    def gene(self):
        if len(self.genes) == 1:
            return next(iter(self.genes))
        else:
            return None

    @property
    def gene_name(self):
        if self.gene:
            return self.gene.name
        else:
            return None

    def collapse_if_possible(self):
        """
        If this serotype contains a single allele, return it.
        """
        if len(self.alleles) == 1:
            return self.alleles[0]
        return None

    @property
    def has_allele(self):
        return len(self.alleles) > 0

    @property
    def mhc_class(self):
        return common_mhc_class(self.alleles)

    @property
    def has_mhc_class(self):
        return self.mhc_class is not None

    @property
    def is_class1(self):
        return is_class1(self.mhc_class)

    @property
    def is_class2(self):
        return is_class2(self.mhc_class)

    @property
    def is_class2_alpha(self):
        return bool(self.alleles) and all(allele.is_class2_alpha for allele in self.alleles)

    @property
    def is_class2_beta(self):
        return bool(self.alleles) and all(allele.is_class2_beta for allele in self.alleles)

    @property
    def annotation_null(self):
        return any(allele.annotation_null for allele in self.alleles)

    @property
    def annotation_cytosolic(self):
        return any(allele.annotation_cytosolic for allele in self.alleles)

    @property
    def annotation_secreted(self):
        return any(allele.annotation_secreted for allele in self.alleles)

    @property
    def annotation_questionable(self):
        return any(allele.annotation_questionable for allele in self.alleles)

    @property
    def annotation_low_expression(self):
        return any(allele.annotation_low_expression for allele in self.alleles)

    @property
    def annotation_aberrant_expression(self):
        return any(allele.annotation_aberrant_expression for allele in self.alleles)

    @property
    def annotation_group(self):
        # designates a group of genomic sequence alleles
        # with identical peptide binding region
        return any(allele.annotation_group for allele in self.alleles)

    @property
    def annotation_pseudogene(self):
        # designates a group of genomic sequence alleles
        # with identical peptide binding region
        return any(allele.annotation_pseudogene for allele in self.alleles)

    @property
    def annotation_splice_variant(self):
        # designates a group of genomic sequence alleles
        # with identical peptide binding region
        return any(allele.annotation_splice_variant for allele in self.alleles)

    def restrict_allele_fields(self, num_fields, drop_annotations=False, drop_mutations=False):
        alleles = unique(
            [
                allele.restrict_allele_fields(num_fields, drop_annotations, drop_mutations)
                for allele in self.alleles
            ]
        )
        return self.copy(alleles=alleles)
