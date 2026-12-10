# AGENTS.md — mhcgnomes

Guide for coding agents working in `mhcgnomes`. Read this before touching code.
---

## Golden Rules

1. **Never commit to `main`.** Always `git checkout -b <feature-branch>` before editing and land via PR.
2. **Every PR bumps the version.** Even doc-only or tooling PRs get at minimum a patch bump in `mhcgnomes/version.py`, committed in the PR itself.
3. **"Done" means merged AND deployed to PyPI.** Never stop at merge. After CI is green and the PR merges, pull a clean `main` and run `./deploy.sh` with **no arguments** (`deploy.py` takes no positional version and burns the full test suite before failing on arg parsing — see `#152` and `docs/releasing.md`). If `deploy.sh` exits 3 waiting for PyPI, follow the printed `twine upload` command rather than re-running `deploy.sh` (the tag is already pushed — `#152`, `#83`). Verify the new version is live on PyPI (`pip index versions mhcgnomes`). Skipping deploy = task not done.
4. **File problems as issues — don't silently work around them.** If you hit a bug here or in a sibling OpenVax / PIRL-UNC repo, open a GitHub issue on the owning repo and link it from the PR.
5. **After a PR ships, triage and look for the next block of work.** Close superseded issues as you notice them, then read open issues across the relevant OpenVax repos and prioritize foundational changes that unblock downstream libraries.
---

## OpenVax Ecosystem Standards

- **Universal dependency floors**: Python **3.11+**, **NumPy 2+ (`numpy>=2,<3`)**, and **Pandas 3+ (`pandas>=3,<4`)** (for packages that use NumPy/Pandas). Do not add or preserve Python <3.11, NumPy 1.x, or Pandas 2.x compatibility shims.
- **Reuse shared OpenVax libraries**:
  - Use **`datacache`** for downloading, caching, and managing external files or datasets — do not reimplement ad-hoc download/cache logic.
  - Use **`mhcgnomes`** for parsing, normalizing, and classifying MHC allele, gene, and species names — never use `startswith("HLA-")` or string/regex hacks (alleles are not always human).
  - Reuse sibling OpenVax libraries (`pyensembl`, `varcode`, `isovar`, `mhctools`, `topiary`, `mhcseqs`, `gtfparse`, `serializable`, `orfdata`, `oncoref`, etc.) rather than duplicating their logic downstream.
- **Simple Python API + thin CLI**: Design a clean, composable Python API first, and expose user workflows through the `mhcgnomes` CLI calling that API. Avoid proliferating one-off scripts in `scripts/` or the repo root — promote reusable workflows into the library API and CLI, and delete superseded one-offs.
- **Living Technical Report & Preprints**:
  - Maintain a **living Technical Report** (e.g., `docs/technical-report.md` or `docs/technical-report/`) covering architecture, scientific methods, data sources, benchmarks/validation, and design decisions. Stamp it with the **package version and date** whenever updated so it stays synchronized with the code.
  - Keep **preprints** (e.g., `preprints/<YYYY-MM-DD>-<slug>/` or `paper/`) as frozen, dated point-in-time snapshots for bioRxiv/JOSS/journal submissions. Do not retroactively mutate a published preprint snapshot to track later code changes — evolve the living Technical Report instead and cut a new dated snapshot when preparing a new submission or revision.
---

## Code Style & Testing (OpenVax Conventions)

- **Design**: Prefer small, focused modules organized around domain concepts, clean pure functions, and lightweight immutable/slotted value objects (`dataclass(frozen=True)`, `__slots__`, or `Serializable`) over deep inheritance or speculative abstractions. Keep diffs small and blast radius minimal; find root causes and remove legacy workarounds decisively.
- **Public API**: Export reusable domain logic explicitly from `mhcgnomes/__init__.py` (`__all__`) with **NumPy-style docstrings** (`Parameters` / `Returns`). Use `logging.getLogger(__name__)` rather than `print()` in library code.
- **Testing** (pre-LLM OpenVax style):
  - Write plain top-level `def test_*():` pytest functions with plain `assert` statements — avoid `unittest.TestCase` and unnecessary `class Test*` wrappers.
  - Prefer testing against real domain objects and small, realistic biological fixtures (under `tests/data/` or `tests/fixtures/`) over heavy `unittest.mock.patch` mocking of internals.
  - Include a regression test for every bugfix where feasible.
  - Avoid tautological tests (e.g., reasserting `pyproject.toml` dependency lists or checking only that a symbol is exported without exercising its behavior).
- **Scientific domain knowledge**: Before changing code or curated data that expresses immunology or genomics semantics, check primary sources (papers, IPD-MHC, IMGT/HLA, UniProt, GenBank, Ensembl/GTF specs). If existing code contradicts primary literature, flag the inconsistency rather than guessing.
---

## Design Preferences & Anti-Slop Rules

- **No private-helper sprawl or weird sidecars**: I hate private helpers: give real logic properly structured, non-private functions with clear responsibility and public APIs. Don't hide useful behavior in `_private` helpers, weird edge-case fields (like `_bind`), or random sidecar/top-level modules (put test/fixture builders under `tests/` or `data/`, not package root).
- **Kill dead shims, empty extras, and weird knobs**: Don't keep empty `pyproject.toml` extras, legacy aliases, or bizarre flags (`allow_ambiguous`, `--help-all` when `--help` should already show it) "just in case." Don't be lazy and hide behind frozen-hash/receipt excuses to keep ugly or misleading names; care about clean, uniform scientific semantics over hash ceremony.
- **Real data subsets & biological sanity checks**: Synthetic unit tests miss real bugs. Add compact unit tests on real data subsets and sanity-check rules against canonical positive controls (e.g., any rule system that throws out a clinically validated positive like PRAME is being too cautious). Get rid of wasted, pointless, or brittle wall-clock tests.
- **Fail early and loudly**: Never silently drop, misalign, or fall back when inputs fall outside what's supported; keep machine-parsed identifiers clean (no spaces or parens in FASTA/output names). Self-review every PR diff and check downstream OpenVax impact even when CI is green.
- **Stop generating gigabytes of waste**: Clean up temporary worktrees, scratch clones, duplicate MkDocs builds, and multi-GB `output/` or `.cache/` folders inside repos and `/tmp`. Extract what you need and delete the rest; reuse `datacache` and shared caches instead of re-downloading per task.
- **Version data separately & release bottom-up**: Version curated datasets as separate checksummed data releases (fetched via `datacache`) instead of coupling them to Python library versions. When changes span repos, merge and deploy upstream deps first (`datacache`/`gtfparse`/`serializable`/`mhcgnomes` -> `pyensembl`/`orfdata`/`mhctools` -> `varcode`/`isovar`/`topiary` -> `vaxrank`), and keep any shared dev venv clean and distinct from repo-local release environments.
- **Don't be a slop machine (docs, figures, CLIs)**: De-slop prose: cut promotional hype (*"one-line change"*) and em-dash filler, and link/explain sibling packages and domain jargon on first mention. Keep living Technical Reports and preprints in Markdown -> PDF with independent, readable single-panel figures (not squished multi-panel grids). Keep CLI `--help` complete, naming consistent, and colors/tab-completion subtle and uniform across libraries.
---

## Verification & Scripts

Before considering any task complete:

1. **`./format.sh`** — formats code with Ruff (line length 100)
2. **`./lint.sh`** — runs `ruff check`, `ruff format --check`, and `ty check` (must pass)
3. **`./test.sh`** — runs pytest with coverage (must pass)
4. For a PR: **CI must be green on GitHub**, then merge, then **`./deploy.sh`** (no arguments).

### Scripts

- `./develop.sh` — creates `.venv` if needed and installs in editable mode
- `./format.sh` — formats `mhcgnomes`, `scripts`, `tests`, `deploy.py`, `release_utils.py` with Ruff
- `./lint.sh` — `ruff check`, `ruff format --check`, and `ty check`
- `./test.sh` — pytest with coverage and RAM-capped worker count
- `./deploy.sh` — takes **no arguments**; gates on `lint.sh` + `test.sh`, builds, tags, and verifies PyPI (see `docs/releasing.md`)
---

## Repo Specifics (mhcgnomes)

- Ruff version is pinned identically in `pyproject.toml` (`[project.optional-dependencies].dev`) and `.pre-commit-config.yaml` so local `./lint.sh`, CI, and pre-commit agree (`#259`). For intentional upgrades, bump both pins in the same PR and re-run `./format.sh && ./lint.sh`.
- Authoritative MHC nomenclature parser used across the entire OpenVax / PIRL-UNC stack.
---

## MHC Nomenclature & Curation Rules

- **Read the literature. Always.** Before changing anything that expresses a
  scientific claim — a gene's class, a species' prefix, a parent-child
  relationship, a pseudogene flag — go and read the source. Do not reason from
  the name, from what is already in the file, or from what sounds right.
- **Do not guess.** If you cannot find a source, say so plainly and leave the
  data alone. "I could not establish this" is a valid, useful answer. A
  confident guess written into a curated ontology is worse than a gap, because
  the next reader cannot tell it from a checked fact.
- **Do not assume our existing curation is right.** It is a secondary source
  and it has been wrong: Patr-AL was class Ia when the paper describing it is
  titled "nonclassical" (#107); `Pren` was claimed by two different genera
  (#110); `Homo sapiens` hung off the root rather than under the primate node,
  so the library denied that humans are primates (#122). Existing tests can
  encode the same errors — check the authority before assuming a failing test
  means your change is wrong.
- **Do not assume our curation is wrong either.** The inverse of the rule
  above, and just as costly. Structure that looks incorrect is often load-
  bearing: `Bubalus bubalis` sits under `Bos sp.` despite being another genus,
  which two readers filed as a bug, but IPD-MHC files water buffalo in the BoLA
  group and detaching it would have broken every published `Bubu-*` class II
  parse. Before changing a structure, check what depends on it — what stops
  parsing, what test covers it, what the papers actually write.
- **Do not generalize one exception into a model.** The buffalo edge is a real
  departure from taxonomy, but reading it as proof that the whole tree is
  "prefix scope, not phylogeny" was an over-correction: exactly one parent link
  in the ontology points at another genus's node. One counterexample bounds a
  rule; it does not replace it.
- **An invariant you assert in prose has to be tested on every path.** The
  first fix for #122 blocked `NHP` from reaching humans through prefix
  inheritance, and the PR said "`NHP-*` still cannot name it" — but three
  other things read the parent link, and `parse("NHP-E*01:01",
  species="Homo sapiens")` duly returned `HLA-E*01:01`. Before claiming a
  guarantee, enumerate the consumers of the thing you changed and test each
  one.
- **Prefer fixing the structure to encoding an exception.** The next attempt at
  #122 kept `NHP` on the primate node and added a `prefix excludes` key, a
  `Species.can_name` predicate and a docs section to explain when to use which
  of two near-identical predicates. Giving `NHP` its own node deleted all three
  and made both questions plain ancestry (#126). If a fix needs a new concept
  to describe a special case, check whether the data can be shaped so the
  special case does not exist.
- **An official designation is not the same as attested usage.** The naming
  rule is mechanical, so several species can derive the same code, and only
  one of them is usually the one that appears in print — the rest are
  synthetic. Before handing a prefix to a species because a committee assigned
  it, check whether anyone has actually published alleles under it. `Caau` is
  designated to *Canis aureus*, which has no deposited sequences, while
  `Caau-DAB` and `Caau-UFA` are in active use for *Carassius auratus*; giving
  the designation the runtime prefix silently broke every goldfish parse.
  Where they conflict, the attested side gets the prefix and the designation
  is recorded as `context only prefixes`.

### Authorities to check

Check the primary source, not a summary of it. When a tool summarizes a page
for you, re-read the specific claim verbatim before acting on it — summaries
invent plausible entries (a summary of the IPD-MHC group list reported "CLA =
cat" and "CeLA = deer"; both are wrong — CLA is goat, CeLA is cetacean).

| Resource | Authoritative for | Where |
|---|---|---|
| IPD-MHC | non-human species designations, prefixes, loci | `ebi.ac.uk/ipd/mhc/group/<CODE>/species` |
| IMGT/HLA | human gene names and pseudogene status | `hla.alleles.org/genes/index.html` |
| Comparative MHC Nomenclature Committee | official prefix assignments (via IPD-MHC) | `ebi.ac.uk/ipd/mhc/committee/` |
| Klein et al. 1990 | the naming rule itself | Immunogenetics 31:217-219, PMID 2329006 |
| de Groot et al. 2019/2020 | primate MHC nomenclature report | Immunogenetics 72:25-36 |
| NCBI Taxonomy / GBIF | species synonymy and rank | for parent-child questions |

The species prefix rule (Klein 1990, restated on every IPD-MHC nomenclature
page) is **first two letters of the genus, last two of the species** — `Patr`
for *Pan troglodytes*. It is mechanical, so a prefix can be checked by
derivation, and a prefix that cannot be derived from a species' binomial does
not belong to it.

### Record the source

**When you establish something from a source, cite it where the data lives** —
a comment in `species.yaml` next to the entry, or in the code next to the rule.
Include the PMID or URL and one line on what it establishes, so the next person
does not have to redo the search. Follow the style already in `species.yaml`:

```yaml
    Ib:
      # PMID 11564803 (Adams, Cooper & Parham, J Immunol 2001;167:3858) named
      # AL a nonclassical class I molecule in its title: only three allotypes,
      # present on ~50% of chimpanzee MHC haplotypes, low expression.
      - AL
```

A finding that is not written down next to the data will be re-litigated.
