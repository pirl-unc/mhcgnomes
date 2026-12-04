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
from collections.abc import Mapping
from dataclasses import dataclass, field
from types import MappingProxyType

from .common import cache
from .parsing_helpers import strip_chars
from .token import Token
from .token_substitution import simplify_tokens


@dataclass(eq=False, repr=False, frozen=True, init=False)
class TokenizationResult:
    tokens: tuple[Token, ...] = field(default_factory=tuple)
    ignored_tokens: tuple[Token, ...] = field(default_factory=tuple)
    attributes: Mapping[str, str] = field(default_factory=dict)
    raw_string: str = ""
    trimmed_string: str = ""

    def __init__(self, tokens, ignored_tokens, attributes, raw_string, trimmed_string):
        object.__setattr__(self, "tokens", tuple(tokens))
        object.__setattr__(self, "ignored_tokens", tuple(ignored_tokens))
        object.__setattr__(self, "attributes", MappingProxyType(dict(attributes)))
        object.__setattr__(self, "raw_string", raw_string)
        object.__setattr__(self, "trimmed_string", trimmed_string)

    def to_tuple(self):
        return (
            self.tokens,
            self.ignored_tokens,
            dict(self.attributes),
            self.raw_string,
            self.trimmed_string,
        )

    @classmethod
    def from_tuple(cls, values):
        tokens, ignored_tokens, attributes, raw_string, trimmed_string = values
        return cls(
            tokens=tokens,
            ignored_tokens=ignored_tokens,
            attributes=attributes,
            raw_string=raw_string,
            trimmed_string=trimmed_string,
        )

    def to_dict(self):
        return {
            "tokens": self.tokens,
            "ignored_tokens": self.ignored_tokens,
            "attributes": dict(self.attributes),
            "raw_string": self.raw_string,
            "trimmed_string": self.trimmed_string,
        }

    @classmethod
    def from_dict(cls, values):
        return cls(**values)

    def copy(self, **kwargs):
        values = self.to_dict()
        values.update(kwargs)
        return self.__class__.from_dict(values)

    def __repr__(self):
        return (
            "TokenizationResult("
            f"tokens={self.tokens}, "
            f"ignored_tokens={self.ignored_tokens}, "
            f"attributes={dict(self.attributes)}, "
            f"raw_string='{self.raw_string}', "
            f"trimmed_string='{self.trimmed_string}'"
            ")"
        )


def deparen(s):
    """
    Remove all interior parantheses from sequence.
    """
    return s.replace("(", "").replace(")", "")


def normalize_token(s):
    """
    Apply all string transformations to turn non-whitespace character sequence
    into a token.
    """
    return strip_chars(deparen(s.lower()), "-, ").strip()


def split_token_sequences(s, token_seps="/"):
    """
    Split string on whitespace. Also split_token_sequences on slashes but preserve
    them in the token sequence.
    """
    results = s.split()
    for sep in token_seps:
        new_results = []
        for part in results:
            for i, sub_part in enumerate(part.split(sep)):
                if i > 0:
                    new_results.append(sep)
                if sub_part:
                    new_results.append(sub_part)
        results = new_results

    return results


def split_and_extract_attributes(s):
    parts = split_token_sequences(s)
    if "=" not in s:
        return parts, {}

    parts_before_attributes = []
    attributes = {}
    found_first_attribute = False
    attribute_key_in_progress = None
    attribute_values_in_progress: list[str] = []

    for part in parts:
        if part.count("=") == 1:
            found_first_attribute = True
            if attribute_key_in_progress:
                attributes[attribute_key_in_progress] = " ".join(attribute_values_in_progress)
            attribute_key_in_progress, first_value = part.split("=")
            attribute_values_in_progress = [first_value]
        elif not found_first_attribute:
            parts_before_attributes.append(part)
        else:
            attribute_values_in_progress.append(part)
    if attribute_key_in_progress:
        attributes[attribute_key_in_progress] = " ".join(attribute_values_in_progress)
    return parts_before_attributes, attributes


_INPUT_CHAR_TRANSLATION = str.maketrans(
    {
        '"': "",
        "'": "",
        # Strip typographic curly quotes just like ASCII quotes.
        "\u2018": "",
        "\u2019": "",
        "\u201c": "",
        "\u201d": "",
        # Fold Unicode hyphens/dashes/minus sign to ASCII hyphen so paper and
        # table names using those characters parse identically to ASCII hyphens.
        "\u2010": "-",  # HYPHEN
        "\u2011": "-",  # NON-BREAKING HYPHEN
        "\u2012": "-",  # FIGURE DASH
        "\u2013": "-",  # EN DASH
        "\u2014": "-",  # EM DASH
        "\u2212": "-",  # MINUS SIGN
    }
)


# Trailing parenthesized point-mutation suffix without the word "mutant", e.g.:
#   "HLA-B*14:01(C67S)", "HLA-B*14:01 (C67S)", "HLA-B*14:01(C67S, Y84A)".
# Restricted to the 20 standard single-letter amino acids + positive integer
# position + amino acid so serotype broad/split parentheses like "HLA-B14(64)"
# or "HLA-A2(Aw68)" are never touched.
_STANDARD_AA = "ACDEFGHIKLMNPQRSTVWY"
_PAREN_MUTATIONS_RE = re.compile(
    rf"\s*\(\s*([{_STANDARD_AA}]\d+[{_STANDARD_AA}]"
    rf"(?:[\s,/]+[{_STANDARD_AA}]\d+[{_STANDARD_AA}])*)\s*\)"
    r"(?:\s+(?:mutant|mutation|mutations))?\s*$",
    re.IGNORECASE,
)


def _expand_parenthesized_mutations(trimmed_name: str) -> str:
    """Rewrite trailing parenthesized point mutations (e.g. ``HLA-A*02:01 (A245V)``) to mutant syntax."""
    match = _PAREN_MUTATIONS_RE.search(trimmed_name)
    if match is None:
        return trimmed_name
    prefix = trimmed_name[: match.start()].strip()
    if not prefix:
        return trimmed_name
    mutations = re.split(r"[\s,/]+", match.group(1).strip())
    return f"{prefix} {' '.join(mutations)} mutant"


_STAR_WHITESPACE_RE = re.compile(r"(?<=[A-Za-z0-9])(?:\s+\*\s*|\s*\*\s+)(?=[0-9A-Za-z])")


def _normalize_star_whitespace(trimmed_name: str) -> str:
    """Collapse stray whitespace adjacent to an allele ``*`` separator (e.g. ``HLA-Cw* 16:01``)."""
    if "*" not in trimmed_name:
        return trimmed_name
    return _STAR_WHITESPACE_RE.sub("*", trimmed_name)


def strip_whitespace_and_remove_quotes(name: str):
    return name.translate(_INPUT_CHAR_TRANSLATION).strip()


@cache
def _cached_tokenize(name):
    """
    Splits name into token sequence and returns TokenizationResult which
    contains a sequence of Token objects.
    """
    name = str(name)
    trimmed_name = strip_whitespace_and_remove_quotes(name)
    tokenize_input = _expand_parenthesized_mutations(_normalize_star_whitespace(trimmed_name))
    raw_string_parts, attributes = split_and_extract_attributes(tokenize_input)
    token_sequences = [normalize_token(p) for p in raw_string_parts]
    tokens = [
        Token(seq, raw_string) for (seq, raw_string) in zip(token_sequences, raw_string_parts)
    ]
    tokens, ignored_tokens = simplify_tokens(tokens)
    return TokenizationResult(
        tokens=tokens,
        ignored_tokens=ignored_tokens,
        attributes=attributes,
        raw_string=name,
        trimmed_string=trimmed_name,
    )


def tokenize(name):
    return _cached_tokenize(name)
