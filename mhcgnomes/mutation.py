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
from dataclasses import dataclass

from .errors import ParseError
from .result import Result


@dataclass(eq=False, repr=False, frozen=True, init=False)
class Mutation(Result):
    """
    Represents a single amino acid mutation in an MHC sequence.

    Mutations are described using standard notation: OriginalAA + Position + MutantAA.
    For example, "N80I" represents asparagine (N) at position 80 mutated to
    isoleucine (I).

    Parameters
    ----------
    pos : int
        The position of the mutation (1-indexed).
    aa_original : str
        The original amino acid (single letter code).
    aa_mutant : str
        The mutant amino acid (single letter code).
    raw_string : str, optional
        The original unparsed string.

    Attributes
    ----------
    pos : int
        The position of the mutation.
    aa_original : str
        The original amino acid.
    aa_mutant : str
        The mutant amino acid.

    Examples
    --------
    >>> mut = Mutation.parse("N80I")
    >>> mut.pos
    80
    >>> mut.aa_original
    'N'
    >>> mut.aa_mutant
    'I'
    >>> mut.to_string()
    'N80I'
    """

    pos: int = 0
    aa_original: str = ""
    aa_mutant: str = ""

    def __init__(self, pos: int, aa_original: str, aa_mutant: str, raw_string: str | None = None):
        Result.__init__(self, raw_string=raw_string)
        self._set_field(self, "pos", pos)
        self._set_field(self, "aa_original", aa_original)
        self._set_field(self, "aa_mutant", aa_mutant)

    def fields(self):
        return ("pos", "aa_original", "aa_mutant")

    def to_string(self, include_species=True, use_old_species_prefix=False):
        return f"{self.aa_original}{self.pos}{self.aa_mutant}"

    mutation_regex = re.compile(r"([a-yA-Y])(\d+)([a-yA-Y])")

    @classmethod
    def get(cls, pos, aa_original, aa_mutant, raw_string=None):
        pos = int(pos)
        aa_original = aa_original.upper()
        aa_mutant = aa_mutant.upper()
        return Mutation(pos, aa_original, aa_mutant, raw_string=raw_string)

    @classmethod
    def parse(cls, seq, raise_on_error=True):
        seq = seq.upper()
        result = cls.mutation_regex.fullmatch(seq)
        if result is None:
            if raise_on_error:
                raise ParseError(f"Allele mutation malformed: '{seq}'")
            else:
                return None
        return cls.get(
            pos=result.group(2),
            aa_original=result.group(1),
            aa_mutant=result.group(3),
            raw_string=seq,
        )
