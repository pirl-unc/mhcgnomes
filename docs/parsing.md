# Parsing guide

This page covers what `parse` returns and how to control it: the candidate
types it ranks, how to restrict results when the input is untrusted, how to
tell an explicit species from an inferred one, and how `species=` and
`default_species=` differ. Read it before running mhcgnomes over data you did
not curate yourself.

## Ensembl protein accessions

Version 3.108.0, 29 December 2026.

Use an explicit MHC prefix and the `ensembl` namespace for a particular
[Ensembl protein](https://www.ensembl.org/info/genome/stable_ids/index.html).
For example, `H2-K*ensembl:ENSMUSP00205064455.1` identifies the
[FVB/NJ H2-K1 translation](https://www.informatics.jax.org/sequence/ENSMUSG00205047450).
The parser preserves an optional version and rejects gene and transcript
identifiers in this namespace. The caller supplies the MHC context.
Parsing validates identifier syntax without querying Ensembl or assigning a haplotype.

## Compact and historical Class I names

Version 3.107.3, 28 December 2026.

The default parser preserves the written allele fields. For numbered macaque
A loci and horse loci, a colon can mark the gene boundary. `Mamu-A2:0501`
means `Mamu-A2*05:01`. In compact `Eqca-1600101` the five digits after locus
16 encode `001:01`. Explicit asterisks take precedence.

Use `use_allele_aliases=True` for a source known to use historical names.

```python
from mhcgnomes import parse

assert parse("BoLA-N:00901").to_string() == "BoLA-N*009:01"
assert parse("BoLA-N:00901", use_allele_aliases=True).to_string() == "BoLA-1*009:01"
assert parse("HLA-A9201", use_allele_aliases=True).to_string() == "HLA-A*02:101:01"
```

For reused labels, check the source accession. [IPD-MHC 3.17.0.0](https://github.com/ANHIG/IPDMHC/blob/23598004a4209aca1526a8036bb1ea6d31f718f4/MHC.xml)
records `Mamu-A2*05:05` on both NHP01867 and NHP01868. The current
NHP01867 designation still begins with those two fields. The alias generator
protects such documented shorter names from historical redirects to other
families. See [registry identities](registry-identities.md) for accession lookup.

## Parsing strategy

It is a fool's errand to curate _all_ possible MHC allele names since that list grows daily as the MHC loci of more people (and non-human animals) are sequenced. Instead, MHCgnomes contains an ontology of curated species and genes and then attempts to parse any given string into multiple candidates of the following types:

- [`Species`](https://github.com/pirl-unc/mhcgnomes/blob/main/mhcgnomes/species.py)
- [`Gene`](https://github.com/pirl-unc/mhcgnomes/blob/main/mhcgnomes/gene.py)
- [`Allele`](https://github.com/pirl-unc/mhcgnomes/blob/main/mhcgnomes/allele.py)
- [`AlleleWithoutGene`](https://github.com/pirl-unc/mhcgnomes/blob/main/mhcgnomes/allele_without_gene.py)
- [`Pair`](https://github.com/pirl-unc/mhcgnomes/blob/main/mhcgnomes/pair.py)
- [`Class2Locus`](https://github.com/pirl-unc/mhcgnomes/blob/main/mhcgnomes/class2_locus.py)
- [`MhcClass`](https://github.com/pirl-unc/mhcgnomes/blob/main/mhcgnomes/mhc_class.py)
- [`Haplotype`](https://github.com/pirl-unc/mhcgnomes/blob/main/mhcgnomes/haplotype.py)
- [`Serotype`](https://github.com/pirl-unc/mhcgnomes/blob/main/mhcgnomes/serotype.py)
- [`Supertype`](https://github.com/pirl-unc/mhcgnomes/blob/main/mhcgnomes/supertype.py)

The set of candidate interpretations for each string are then
ranked according to heuristic rules. For example, a string will be
preferentially interpreted as an [`Allele`](https://github.com/pirl-unc/mhcgnomes/blob/main/mhcgnomes/allele.py) rather
than a [`Serotype`](https://github.com/pirl-unc/mhcgnomes/blob/main/mhcgnomes/serotype.py)
or [`Haplotype`](https://github.com/pirl-unc/mhcgnomes/blob/main/mhcgnomes/haplotype.py).

## Which result type means what

Several result types are legitimate MHC designations without being molecules,
which is why `HLA-DR15` and `BoLA-DR` parse cleanly but yield no allele:

| Type | Means | Example |
| --- | --- | --- |
| `Allele` | A specific allele | `HLA-A*02:01` |
| `Gene` | A locus, no allele given | `Patr-AL` |
| `Pair` | Class II alpha/beta pairing | `HLA-DPA1*01:03/DPB1*06:01` |
| `AlleleWithoutGene` | Allele name whose gene is unknown | `BoLA-D18.4` |
| `Class2Locus` | A class II locus family | `BoLA-DR` |
| `Serotype` | Serological group, may cover many alleles | `HLA-DR15` |
| `Haplotype` | Named haplotype | `H2-b` |
| `Supertype` | Functional grouping of alleles | `HLA-A02` |
| `MhcClass` | Just a class, with or without species | `HLA class I` |
| `Species` | Only a species was named | `HLA` |

### One allele or an allele group?

An `Allele` can also be an allele group. In IMGT/HLA and IPD-MHC names the
first field is the group and the second names a protein, so `HLA-A*02` is a
group and `HLA-A*02:01` is one allele. `is_allele_group` classifies the written name; it does not validate a molecule.
False does not establish registry membership, a complete sequence, normal
expression, or suitability for a binding predictor.
Field counts alone go wrong both ways: `HLA-MICA*001` is one complete allele,
and `SLA-1*15XX` is a group.

```python
>>> from mhcgnomes import parse
>>> [parse(name).is_allele_group for name in ["HLA-A*02", "HLA-A*02:01", "H2-Kb"]]
[True, False, False]
>>> [parse(name).is_allele_group for name in ["HLA-MICA*001", "SLA-1*15XX"]]
[False, True]
```

Old names are recognized only after alias resolution. NetMHC's `Mamu-A01` is
an allele in the `Mamu-A1*001:01` lineage once `use_allele_aliases=True` resolves it.
Without alias resolution it stays the one-field `Mamu-A*01` and reads as a
group. Unknown names can still parse: validate the sequence and any downstream
requirements separately. G/P groups also require separate handling.

```python
>>> parse("Mamu-A01", use_allele_aliases=True).is_allele_group
False
>>> parse("Mamu-A01").is_allele_group
True
```

### Names that stay genes: `H-2-Qa1` and `H-2-Qa2`

NetMHCpan 4.1 and 4.2 list `H-2-Qa1` and `H-2-Qa2` as predictable molecules.
mhcgnomes parses them, and the `H2-` spellings, as class-Ib `Gene` results for
`H2-T23` and `H2-Q7`: the pseudosequences NetMHCpan ships for them are consistent with
those mouse proteins. It does not return an `Allele`, because Qa-1 is polymorphic
(Qa-1a, b, c, d) and the predictor does not say which one it uses. A `Gene`
has no `is_allele_group`; check `isinstance(result, Gene)` and read `name` and
`mhc_class`. A caller that needs one molecule should treat these two gene
names as the predictor's own identifiers, not infer an allele.

```python
>>> g = parse("H-2-Qa1")
>>> type(g).__name__, g.to_string(), g.mhc_class
('Gene', 'H2-T23', 'Ib')
```

## Parsing untrusted input

`parse` accepts anything that looks like MHC nomenclature, which is the right
default for a known-good allele list and the wrong one for free text. Scanning
curator notes or a spreadsheet column, "it parsed" is not the same as "this is
an MHC molecule": a stray `HLA class I` is a valid `MhcClass`, and a bare `d`
is a valid mouse `Haplotype`.

Say what you will accept, and let anything else come back as `None`:

```python
from mhcgnomes import parse, Allele, Gene, Pair

result = parse(token, required_result_types=(Allele, Gene, Pair), raise_on_error=False)
if result is None:
    continue  # not an MHC molecule
```

```
HLA-A*02:01                -> Allele        n/a                 -> None
H2-K*b                     -> Allele        -                   -> None
Patr-AL                    -> Gene          HLA class I         -> None
HLA-DPB1*06:01/DPA1*01:03  -> Pair          d                   -> None
```

This is more robust than filtering on the returned type yourself, since it also
prevents a lower-ranked interpretation from being chosen in the first place.

## Trailing class qualifiers

An allele or allele pair followed by a class qualifier is not accepted as one
entity: `parse("HLA-A*02:01 class I", raise_on_error=False)` returns `None`, as
do the `MHC class I` and `HLA class I` variants. This avoids silently discarding
a qualifier that can represent additional untyped material. The same rule applies
to class II and allele groups. Without `raise_on_error=False`, it raises
`ParseError`; DataFrame and CLI tolerant output retain the input as an error row.

Leading descriptions such as `human class I HLA-A*02:01`, standalone classes such
as `HLA class I`, and named haplotype restrictions such as `H2-b class I` remain
supported. Parsing a name is not evidence of biological validity or complete
sample typing.

## Was the species explicit, or guessed?

Species inference is right most of the time and load-bearing when it is wrong.
A bare gene symbol can carry a species you never supplied, and the default
species means a deliberately generic string still comes back with one:

```python
>>> import mhcgnomes
>>> from mhcgnomes import parse
>>> parse("Gaga-BLB2*02").species_source
'explicit'
>>> parse("BLB2*02").species_source     # inferred from the gene name
'inferred'
>>> parse("MHC class II").species_source  # fell back to default_species
'default'
```

`result.species_from_input` is the boolean form, true only for `explicit` — it
answers the question a caller actually has: did I supply this species, or did
the parser? To reject anything you did not name outright — the right rule when
validating curated data — ask for it at parse time:

```python
>>> parse("BLB2*02", require_explicit_species=True, raise_on_error=False) is None
True
```

Provenance is not part of a result's identity: two alleles that differ only in
how their species was determined still compare equal and hash the same. It is
also computed only when asked, so it costs nothing if you never look.

## Prefix display policy (`ATTESTED` default, `CURATED` compact mode)

`HLA-A*02:01` and `CyanCaer-DAB1` look alike, but only the first is published
nomenclature — the second was minted here so the blue tit would have a unique
compact prefix. `prefix_provenance` tells them apart, and by default
(`ATTESTED`) mhcgnomes prints short prefixes only where a source attests them
and prints the concatenated full binomial otherwise. Callers that want the
compact curated/4+4 output form can opt into `CURATED`:

```python
>>> from mhcgnomes.prefix_display_policy import prefix_display_policy, CURATED
>>> parse("CyanCaer-DAB1").to_string()
'CyanistesCaeruleus-DAB1'
>>> with prefix_display_policy(CURATED):
...     parse("CyanCaer-DAB1").to_string()
'CyanCaer-DAB1'
>>> parse("HLA-A*02:01").to_string()   # designated, so unchanged under either policy
'HLA-A*02:01'
```

Both 2+2/4+4 and full-binomial spellings parse under either policy, and group
labels such as `SLA` and `BoLA` keep their labels. `set_prefix_display_policy`
is the process-wide form; the policy is thread-local.

## Gene symbols shared by several species

A gene symbol only carries a species when it belongs to one lineage. `DRB1` is
declared by 45 species across humans, cattle, dogs and horses, so on its own it
names none of them:

```python
>>> parse("DRB1*01:01", default_species=None, raise_on_error=False) is None
True
>>> parse("DRB1*01:01").to_string()  # with the default species, as before
'HLA-DRB1*01:01'
>>> parse("BLB2*02").to_string()  # chicken and the Galliformes node: one lineage
'Gaga-BLB2*02'
```

A species that uses a shared symbol but does not own its bare form says so in
the ontology with `context only`, which is why `BF2*02:01` still resolves to
the chicken although the guineafowl also has a BF2.

Gene lookup is case- and separator-normalizing, so some symbols differ only in
spelling. Where they do, your spelling decides:

```python
>>> parse("Ia1").species.name   # Paralichthys olivaceus spells it this way
'Paralichthys olivaceus'
>>> parse("IA1").species.name   # Chrysolophus pictus spells it this way
'Chrysolophus pictus'
>>> parse("ia1", raise_on_error=False) is None  # neither, so neither is named
True
```

A species you name outright still wins over a spelling that points elsewhere —
`OS=Mus musculus GN=Mr1` is a mouse gene even though *Rattus sp.* is the entry
that spells `MR1` as `Mr1`.

## Species-directed parsing

`species=` constrains parsing to a single species. The final parsed object
must match that species exactly, or parsing fails. This is useful when you
know the organism and want to reject cross-species mismatches:

```python
>>> mhcgnomes.parse("BoLA-DRB3*01:01", species="Bos taurus").to_string()
'Bota-DRB3*01:01'
>>> mhcgnomes.parse("HLA-A*02:01", species="Bos taurus", raise_on_error=False) is None
True
>>> mhcgnomes.parse("A*02:01", species="Homo sapiens").species.name
'Homo sapiens'
```

When the input uses an ancestor prefix (like `BoLA` for genus-level *Bos sp.*),
`species=` rewrites the result to the requested descendant species if valid.

`default_species=` is a less strict alternative — it provides a fallback
species hint for inputs that don't contain a species prefix, but does not
reject inputs that resolve to a different species:

```python
>>> mhcgnomes.parse("A*02:01", default_species="Homo sapiens").species.name
'Homo sapiens'
>>> mhcgnomes.parse("DMA", default_species="Chelonia mydas").species.name
'Chelonia mydas'
```

## Resolving legacy allele names

Alias resolution is opt-in: `parse(name, use_allele_aliases=True)`. It follows
curated renames to their terminal target. Lookup tries the supplied gene first,
then its canonical name and sorted alternate names, so the answer does not
depend on Python's hash seed.

Colons are meaningful in alias keys. A legacy digit string is looked up before
it is split into modern fields:

```pycon
>>> parse("HLA-A*02172", use_allele_aliases=True).to_string()
'HLA-A*02:17:02:01'
>>> parse("HLA-A*02:172", use_allele_aliases=True).to_string()
'HLA-A*02:172'
```

A modern two-field name is not expanded merely because its colon-free spelling
is a legacy key. For example, `HLA-B*08:01` retains two fields, while the old
`HLA-B*0801` resolves to `HLA-B*08:01:01:01`. Explicit modern-name renames still
apply. Alias tables are curated historical data, not a live registry validator;
see [#238](https://github.com/pirl-unc/mhcgnomes/issues/238) for the remaining
current-name conflicts found in the registry audit.

## Missing inputs and DataFrames

`parse`, `Parser.parse`, and `parse_gene_class` treat `None` and scalar missing
values such as float NaN, `pandas.NA`, and NaT consistently: they raise `ParseError`
by default or return `None` with `raise_on_error=False`. `infer_mhc_class` returns
`None` for these values. Other non-string inputs, including numbers, bytes,
booleans, lists and arrays, always raise `TypeError`. Strings are not coerced;
a literal `"nan"` remains text for the parser.

`dataframe_from_string_list` forwards parser options and preserves one row per
input in tolerant mode:

```python
>>> from mhcgnomes import dataframe_from_string_list
>>> frame = dataframe_from_string_list(
...     ["HLA-A*02:01", None, "zzz-not-mhc", "H2-b"], raise_on_error=False)
>>> frame["type"].tolist()
['Allele', 'ParseError', 'ParseError', 'Haplotype']
>>> frame["error"].iloc[1]
'Missing MHC name'
```

Pass `species`, `use_allele_aliases`, `require_explicit_species`,
`required_result_types`, or other `parse` options as keywords. The default
`raise_on_error=True` stops at the first parse failure. Tolerant mode catches
only `ParseError`; invalid types and invalid options still raise.

Common columns describe the input, result type, normalized/compact names,
species, short `gene_name`, MHC class, properties and error. Available legacy
`to_record()` fields follow, including full `gene` and `allele` identifiers.
Input values and order are preserved; a pandas Series' index is not reused.
Empty input produces zero rows with the common outcome columns. Haplotype
results have those common columns even without a record schema.

`dataframe_from_parsed_objects` accepts result objects and, with
`raise_on_error=False`, `None`/`ParseError` outcomes. Its input column uses
`raw_string`, or `None` when the original text is unavailable. Both DataFrames
and CLI rendering share the public [outcome-row API](helper-api.md).

## Parsing a table and reusing gene classifications

For a table, `dataframe_from_string_list` preserves input order and accepts the
same filters as `parse`. With `raise_on_error=False`, missing and invalid names
keep their rows and carry an error message.

```python
from mhcgnomes import dataframe_from_string_list

table = dataframe_from_string_list(
    ["HLA-A*02:01", "Mamu-A1*001:01", "n/a"], only_class1=True, raise_on_error=False
)
```

If you already have a parsed object, `build_gene_class_info_from_parsed(result, name)`
describes that interpretation. For the independent classification of the original
string, use `parse_gene_class(name)`. It can classify names rejected by a restricted
parse and may choose a different interpretation when aliases or filters apply.

## Cold parsing benchmark

Version 3.107.0, 23 December 2026. The scalar benchmark uses the first 20,000
distinct names in file order from the [MHCflurry 2.3.0 presentation bundle](https://github.com/openvax/mhcflurry/releases/download/2.3.0/models_class1_presentation.20260928.tar.bz2).
It checks the CSV digest, runs one class I parse and one gene classification per
name with aliases off and then on, and repeats the same 80,000 calls warm.
Imports and file reads precede the timer.

```bash
PYTHONPATH=. python evaluation/benchmark_parsing.py models/affinity_predictor/allele_sequences.csv
```

Medians of three fresh single-process runs on an Apple M1 Pro, macOS arm64,
CPython 3.12.6, using the [issue #382 loop](https://github.com/pirl-unc/mhcgnomes/issues/382).
Peak RSS includes imports. System load affects wall time.

| Version | Cold wall | Cold CPU | Warm wall | Warm CPU | Peak RSS |
| --- | ---: | ---: | ---: | ---: | ---: |
| 3.106.0 | 6.659 s | 4.165 s | 0.871 s | 0.567 s | 207 MiB |
| 3.107.0 | 0.403 s | 0.392 s | 0.091 s | 0.090 s | 102 MiB |

Each pass returned 40,000 parsed results and 40,000 classifications.
Use `--snapshot results.jsonl` after the CSV argument and compare files from two
checkouts with `cmp`. This checks all 20,205 names plus 14 controls with both
alias policies, including normalized names, annotations, species provenance,
gene classification and errors. The two releases produced identical files.

The scalar functions share a bounded cache for explicit class I names with
standard numeric fields. They consult the species and gene ontology and defer
alias keys, registry identities, names requiring padding, suffixes and ambiguous
syntax to the full parser. No table is loaded to prime this cache.

### Compact NetMHCpan names and longer allele fields

Version 3.107.2, 24 December 2026. The same loop also runs on all 11,101
distinct first-column names in the checked-in [NetMHCpan 4.1](https://services.healthtech.dtu.dk/services/NetMHCpan-4.1/)
inventory. Omit the CSV argument to make 44,404 calls per pass.

```bash
PYTHONPATH=. python evaluation/benchmark_parsing.py
```

Both versions returned 22,198 class I parses and 22,198 classifications.
`BoLA-amani.1` and `BoLA-gb1.7` parse without filters but lack a curated
class. The benchmark checks these two expected omissions under both alias
policies and fails on any other missing result.

The table compares three fresh processes per workload and version on the
same M1 Pro with CPython 3.12.6. Values are medians. The machine was under
variable load, so wall times include substantial scheduling delays.

| Input | Version | Cold wall | Cold CPU | Warm wall | Warm CPU | Peak RSS |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| MHCflurry | 3.107.1 | 1.056 s | 0.530 s | 0.274 s | 0.109 s | 105 MiB |
| MHCflurry | 3.107.2 | 0.843 s | 0.331 s | 0.142 s | 0.048 s | 107 MiB |
| NetMHCpan | 3.107.1 | 22.120 s | 8.324 s | 1.771 s | 0.361 s | 158 MiB |
| NetMHCpan | 3.107.2 | 2.307 s | 0.862 s | 0.109 s | 0.052 s | 99 MiB |

The scalar shortcut recognizes numeric fields on longer loci such as
`Mamu-B16*01:01`, four-digit second fields such as `HLA-A*02:1000`, and
compact HLA names such as `HLA-A02:01`. It preserves the input spelling.
A compact name can also identify a serotype. For example, `HLA-B39:01`
can match `B3901` when punctuation is ignored. The full parser chooses
among these interpretations using the requested filters.

The allele cache holds up to 65,536 entries, including separate filtered
and unfiltered results because the nested gene can keep different raw
spellings. A second cache holds up to 32,768 classifications by input
spelling under the default species policy. It uses the same classification
function as the full parser.
