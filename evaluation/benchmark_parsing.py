"""Run the MHCflurry (#382) or NetMHCpan (#386) workload in a fresh interpreter.

Pass the MHCflurry 2.3.0 presentation bundle's allele_sequences.csv or omit it
for the checked-in NetMHCpan 4.1 inventory. Imports, file I/O and optional
JSONL comparisons are outside the two independently timed passes.
"""

import argparse
import csv
import hashlib
import json
import platform
import resource
import sys
from pathlib import Path
from time import perf_counter, process_time

from mhcgnomes import (
    AccessionedAllele,
    Allele,
    AlleleWithoutGene,
    Gene,
    GeneClassInfo,
    ParseError,
    __version__,
    parse,
    parse_gene_class,
)

CSV_SHA256 = "0967249e8d73dc06a675ecfafae71f03f90d13a274bb1c0122140d22d521df8a"


def restricted_parse(name, aliases, raise_on_error):
    return parse(
        name,
        only_class1=True,
        use_allele_aliases=aliases,
        required_result_types=[Allele, AlleleWithoutGene, AccessionedAllele, Gene],
        preferred_result_types=[Allele, AccessionedAllele],
        infer_class2_pairing=False,
        collapse_singleton_haplotypes=True,
        collapse_singleton_serotypes=True,
        raise_on_error=raise_on_error,
    )


def bench(names, label, expected_missing=()):
    missing = []
    start, cpu = perf_counter(), process_time()
    for aliases in (False, True):
        for name in names:
            result = restricted_parse(name, aliases, False)
            info = parse_gene_class(name, raise_on_error=False)
            if result is None or info is None:
                missing.append((aliases, name, result is None, info is None))
    elapsed, used = perf_counter() - start, process_time() - cpu
    expected = [
        (aliases, name, True, True) for aliases in (False, True) for name in expected_missing
    ]
    if missing != expected:
        raise ValueError(f"Unexpected missing outcomes: {missing[:10]!r}, expected {expected!r}")
    successes = 2 * len(names) - len(missing)
    rss = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    mib = rss / (1024**2 if sys.platform == "darwin" else 1024)
    print(
        f"{label}: wall {elapsed:.4f}s CPU {used:.4f}s peak {mib:.1f} MiB "
        f"parsed {successes} classified {successes}",
        flush=True,
    )


def snapshot(fn, *args, **kwargs):
    try:
        result = fn(*args, **kwargs)
    except (ParseError, ValueError, TypeError) as exc:
        return [type(exc).__name__, str(exc)]
    if result is None:
        return None
    return [
        type(result).__name__,
        result.to_string(),
        result.raw_string,
        getattr(getattr(result, "gene", None), "raw_string", None),
        getattr(result, "annotations", ()),
        result.species_source,
        result.to_record()
        if isinstance(result, (Allele, GeneClassInfo))
        else getattr(result, "mhc_class", None),
    ]


def write_snapshot(names, path):
    controls = [
        "HLA-B3901",
        "HLA-A*02172",
        "Mamu-B*08",
        "DLA-DRB1*09701",
        "H-2-Db",
        "Gaga-B11",
        "HLA-DRB1*04:XX",
        "A*02:01",
        "HLA-A*02:01/HLA-A*03:01",
        "HLA-Z*01:01",
        "n/a",
        "???",
        None,
        123,
    ]
    with path.open("w") as out:
        for name in names + controls:
            for aliases in (False, True):
                row = [
                    name,
                    aliases,
                    snapshot(restricted_parse, name, aliases, True),
                    snapshot(parse, name, use_allele_aliases=aliases),
                    snapshot(parse_gene_class, name),
                ]
                print(json.dumps(row, sort_keys=True), file=out)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("csv", type=Path, nargs="?", help="MHCflurry presentation allele table")
    parser.add_argument("--snapshot", type=Path, help="Write JSONL for comparison across versions")
    args = parser.parse_args()
    if args.csv is None:
        inventory = Path(__file__).with_name("netmhcpan-4.1-alleles.txt")
        names = list(
            dict.fromkeys(line.split("\t")[0] for line in inventory.read_text().splitlines())
        )
        if len(names) != 11_101:
            parser.error("Expected 11,101 distinct NetMHCpan names")
        # Both parse without filters but have no curated MHC class.
        expected_missing = ("BoLA-amani.1", "BoLA-gb1.7")
    else:
        if hashlib.sha256(args.csv.read_bytes()).hexdigest() != CSV_SHA256:
            parser.error("Expected the MHCflurry 2.3.0 presentation allele table from #382")
        with args.csv.open(newline="") as f:
            names = [r["allele"] for r in csv.DictReader(f)]
        if len(set(names[:20_000])) != 20_000:
            parser.error("Expected 20,000 distinct names")
        expected_missing = ()
    print(__version__, platform.machine(), platform.python_version())
    bench(names[:20_000], "cold", expected_missing)
    bench(names[:20_000], "warm", expected_missing)
    if args.snapshot:
        write_snapshot(names, args.snapshot)
