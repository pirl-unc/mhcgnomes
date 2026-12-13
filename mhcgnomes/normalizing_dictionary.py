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

from collections import defaultdict
from collections.abc import Mapping, MutableMapping

from .common import normalize_string


class NormalizingDictionary(MutableMapping):
    """
    Like a regular dictionary but all keys get normalized by a user
    provided function.

    Caution: the number of items in keys() and values() for this dictionary
    may differ because two distinct keys may be transformed to the same
    underlying normalized key and thus will share a value.
    """

    def __init__(self, *pairs, normalize_fn=normalize_string, default_value_fn=None):
        self.store = {}
        self.original_to_normalized_key_dict = {}
        self.normalized_to_original_keys_dict = defaultdict(set)
        self.normalize_fn = normalize_fn
        self.default_value_fn = default_value_fn
        self._frozen = False
        self.update_pairs(pairs)

    def copy(self):
        keys = list(self.keys())
        values = [self.__getitem__(k) for k in keys]
        pairs = zip(keys, values)
        return NormalizingDictionary(
            *pairs, normalize_fn=self.normalize_fn, default_value_fn=self.default_value_fn
        )

    def freeze(self):
        self._frozen = True
        return self

    @property
    def is_frozen(self):
        return self._frozen

    def _check_mutable(self):
        """Raise ``TypeError`` if this dictionary has been frozen."""
        if self._frozen:
            raise TypeError("NormalizingDictionary is frozen")

    def update_pairs(self, pairs):
        self._check_mutable()
        # populate dictionary with initial values via calls to __setitem__
        for k, v in pairs:
            self[k] = v

    def update(self, other_dict=(), /, **kwargs):
        self._check_mutable()
        if isinstance(other_dict, Mapping):
            self.update_pairs(other_dict.items())
        else:
            self.update_pairs(other_dict)
        if kwargs:
            self.update_pairs(kwargs.items())

    def __getitem__(self, k):
        k_normalized = self.normalize_fn(k)
        if k_normalized not in self.store:
            if self.default_value_fn is not None:
                if self._frozen:
                    return self.default_value_fn()
                self[k] = self.default_value_fn()
            else:
                raise KeyError(k)
        return self.store[k_normalized]

    def __setitem__(self, k, v):
        self._check_mutable()
        k_normalized = self.normalize_fn(k)
        self.original_to_normalized_key_dict[k] = k_normalized
        self.normalized_to_original_keys_dict[k_normalized].add(k)
        self.store[k_normalized] = v

    def __delitem__(self, k):
        self._check_mutable()
        k_normalized = self.normalize_fn(k)
        if k_normalized not in self.store:
            raise KeyError(k)
        del self.store[k_normalized]
        original_keys = self.normalized_to_original_keys_dict.pop(k_normalized, set())
        for orig_k in original_keys:
            self.original_to_normalized_key_dict.pop(orig_k, None)

    def __contains__(self, k):
        k_normalized = self.normalize_fn(k)
        return k_normalized in self.store

    def original_keys(self, k):
        """
        Returns set of original keys which match the normalized representation
        of the given key.
        """
        k_normalized = self.normalize_fn(k)
        original_keys = self.normalized_to_original_keys_dict.get(k_normalized)
        if original_keys is None:
            return set()
        return set(original_keys)

    def original_key(self, k, default_value=None, pick_best_fn=None):
        """
        Attempts to get a single original key matching which has
        the same the normalized representation as the given input,
        but may raise an exception if there are more than one original
        key that matches.
        """
        ks = list(self.original_keys(k))

        if len(ks) == 0:
            if default_value is None:
                raise KeyError(k)
            else:
                return default_value
        elif len(ks) > 1:
            if pick_best_fn is None:
                raise ValueError(f"Key '{k}' matches multiple entries: {ks}")
            else:
                return pick_best_fn(ks)
        else:
            return ks[0]

    def get(self, k, v=None):
        return self.store.get(self.normalize_fn(k), v)

    def keys(self):
        return self.original_to_normalized_key_dict.keys()

    def normalized_keys(self):
        return self.store.keys()

    def key_sets_aligned_with_values(self):
        """
        Returns all of the original keys associated with each item
        of values
        """
        results = []
        for normalized_key in self.normalized_keys():
            original_keys = self.normalized_to_original_keys_dict[normalized_key]
            results.append((normalized_key, set(original_keys)))
        return results

    def keys_aligned_with_values(self):
        """
        Returns one of the original keys associated with each item
        of values
        """
        for normalized_key, original_keys in self.key_sets_aligned_with_values():
            if len(original_keys) == 0:
                raise ValueError(f"Key set unexpectedly empty for '{normalized_key}'")
            yield sorted(original_keys)[0]

    def values(self):
        return self.store.values()

    def __iter__(self):
        yield from self.keys_aligned_with_values()

    def items(self):
        return zip(self.keys_aligned_with_values(), self.values())

    def to_dict(self):
        return dict(self.items())

    def map_values(self, fn):
        pairs = []
        for k, v in self.items():
            v2 = fn(v)
            pairs.append((k, v2))

        return NormalizingDictionary(
            *pairs, normalize_fn=self.normalize_fn, default_value_fn=self.default_value_fn
        )

    def map_keys(self, fn):
        pairs = [(fn(k), v) for (k, v) in self.items()]
        return NormalizingDictionary(
            *pairs, normalize_fn=self.normalize_fn, default_value_fn=self.default_value_fn
        )

    def invert(self):
        """
        Returns a NormalizingDictionary where every value
        is associated with a set of keys which mapped to it. When
        values are collections (list, set, or tuple) then the elements
        of the collection are turned into individual keys.
        """
        result = NormalizingDictionary(normalize_fn=self.normalize_fn, default_value_fn=set)

        for k, v in self.items():
            if isinstance(v, (list, tuple, set)):
                values = v
            else:
                values = [v]

            for vi in values:
                result[vi].add(k)
        return result

    def __len__(self):
        return len(self.store)

    @classmethod
    def from_dict(cls, d, normalize_fn=normalize_string, default_value_fn=None):
        if type(d) is NormalizingDictionary:
            return d.copy()
        result = cls(*d.items(), normalize_fn=normalize_fn, default_value_fn=default_value_fn)
        if len(d) != 0:
            assert len(result) > 0
            assert len(result.store) > 0
            assert len(result.original_to_normalized_key_dict) > 0
            assert len(result.normalized_to_original_keys_dict) > 0
        return result

    def __str__(self):
        s = (
            f"<NormalizingDictionary with {len(self.store)} unique items, "
            f"normalize_fn={self.normalize_fn}, "
            f"default_value_fn={self.default_value_fn}>"
        )
        all_items = list(self.items())

        for i, (k, v) in enumerate(all_items):
            s += f"\n\t{k}: {v}"
            if i > 10:
                s += "\n..."
                break
        return s

    def __repr__(self):
        return str(self)
