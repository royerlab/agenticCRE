#!/usr/bin/env python
"""
Resolve the schema-v1 ``tf_roles.yaml`` citations against PubMed.

Schema version 1 of ``src/agenticcre/data/tf_roles.yaml`` carried a
``citations`` list of PMIDs on every entry. Schema version 2 removed the
field. ``comp_bio_tools.ROLE_EVIDENCE_CAVEAT`` quotes a statistic about
why, and this script is how that statistic is produced. Run it to
reproduce the numbers in the caveat.

The script reports two quantities, both machine-checkable:

1. How many unique PMIDs return no PubMed record at all.
2. For how many citation instances the citing gene is not named anywhere
   in the cited record.

Quantity 2 uses one stated rule: a citation instance COUNTS AS NAMING its
gene when the gene symbol, or any alias NCBI Gene lists for that symbol in
that organism, occurs as a whole token in the record's title, abstract,
author keywords or MeSH descriptors. The rule is a proxy, not a verdict on
whether the paper supports the annotation, and the script prints every
token match so a reader can judge each one. On the schema-v1 file 3 of the
10 matches rest on a token that does not identify the citing gene, so the
rule is generous and the count it reports is a floor.

Usage:
    git show release/v1-public:src/agenticcre/data/tf_roles.yaml > v1.yaml
    python scripts/maintenance/verify_tf_roles_citations.py v1.yaml

Requires network access to https://eutils.ncbi.nlm.nih.gov.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from typing import Any, Dict, List, Set

import yaml

EUTILS = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils"
ORGANISM_SCIENTIFIC_NAME = {
    "zebrafish": "Danio rerio",
    "human": "Homo sapiens",
    "mouse": "Mus musculus",
}
#: NCBI asks for at most 3 requests per second without an API key.
REQUEST_INTERVAL_S = 0.4
#: NCBI still answers 429 under load, so back off and retry.
MAX_ATTEMPTS = 6


def _open(url: str, timeout: int = 180) -> bytes:
    """Fetch one URL, retrying an HTTP 429 with exponential backoff."""
    for attempt in range(MAX_ATTEMPTS):
        try:
            with urllib.request.urlopen(url, timeout=timeout) as response:
                return response.read()
        except urllib.error.HTTPError as exc:
            if exc.code != 429 or attempt == MAX_ATTEMPTS - 1:
                raise
            time.sleep(2.0 * (attempt + 1))
    raise RuntimeError("unreachable")


def _get_json(url: str) -> Dict[str, Any]:
    return json.loads(_open(url).decode())


def read_citations(path: str) -> List[Dict[str, Any]]:
    """Return one record per YAML entry that carries a citation list."""
    entries = yaml.safe_load(open(path))
    return [
        {"tf": e["tf"], "organism": e["organism"], "citations": e["citations"]}
        for e in entries
        if e.get("citations")
    ]


def resolve_pubmed_records(pmids: List[str]) -> Dict[str, Dict[str, str]]:
    """
    Return ``{pmid: record}`` for every PMID PubMed can summarise.

    A PMID absent from the result has no PubMed record. The record holds
    the title, abstract, author keywords and MeSH descriptors.
    """
    resolvable: List[str] = []
    for start in range(0, len(pmids), 50):
        batch = pmids[start:start + 50]
        summary = _get_json(
            f"{EUTILS}/esummary.fcgi?db=pubmed&retmode=json&id=" + ",".join(batch)
        )["result"]
        for pmid in batch:
            record = summary.get(pmid) or {}
            if record and "error" not in record:
                resolvable.append(pmid)
        time.sleep(REQUEST_INTERVAL_S)

    records: Dict[str, Dict[str, str]] = {}
    for start in range(0, len(resolvable), 50):
        batch = resolvable[start:start + 50]
        root = ET.fromstring(
            _open(f"{EUTILS}/efetch.fcgi?db=pubmed&retmode=xml&id=" + ",".join(batch))
        )
        for article in root.iter("PubmedArticle"):
            pmid = article.findtext(".//MedlineCitation/PMID")
            title_node = article.find(".//ArticleTitle")
            records[pmid] = {
                "title": "".join(title_node.itertext()) if title_node is not None else "",
                "abstract": " ".join(
                    "".join(node.itertext()) for node in article.iter("AbstractText")
                ),
                "keywords": " ".join(node.text or "" for node in article.iter("Keyword")),
                "mesh": " ".join(
                    node.text or "" for node in article.iter("DescriptorName")
                ),
            }
        time.sleep(REQUEST_INTERVAL_S)
    return records


def name_forms(symbol: str) -> Set[str]:
    """
    Return the written forms of one gene symbol.

    A symbol ending in digits also appears hyphenated and spaced in older
    papers ("en1", "en-1", "en 1"). A zebrafish ohnolog suffix is dropped
    so "en2a" also matches "en2". A form under 3 characters is discarded:
    a one- or two-letter token matches too much English text to carry
    information.
    """
    symbol = symbol.strip().lower()
    if len(symbol) < 3:
        return set()
    forms = {symbol}
    trailing_digits = re.match(r"^(.*?[a-z])(\d+)$", symbol)
    if trailing_digits:
        stem, digits = trailing_digits.groups()
        forms.add(f"{stem}-{digits}")
        forms.add(f"{stem} {digits}")
    ohnolog = re.match(r"^([a-z]+\d+)([ab])$", symbol)
    if ohnolog:
        forms |= name_forms(ohnolog.group(1))
    return forms


def gene_aliases(symbol: str, organism: str) -> Set[str]:
    """Return the written forms of a symbol plus every NCBI Gene alias."""
    term = f'{symbol}[sym] AND "{ORGANISM_SCIENTIFIC_NAME[organism]}"[orgn]'
    gene_ids = _get_json(
        f"{EUTILS}/esearch.fcgi?db=gene&retmode=json&term="
        + urllib.parse.quote(term)
    )["esearchresult"].get("idlist", [])
    time.sleep(REQUEST_INTERVAL_S)

    forms = name_forms(symbol)
    if not gene_ids:
        return forms
    summary = _get_json(
        f"{EUTILS}/esummary.fcgi?db=gene&retmode=json&id=" + ",".join(gene_ids)
    )["result"]
    time.sleep(REQUEST_INTERVAL_S)
    for gene_id in gene_ids:
        record = summary.get(gene_id) or {}
        names = [record.get("name", ""), record.get("nomenclaturesymbol", "")]
        names += record.get("otheraliases", "").split(",")
        for name in names:
            forms |= name_forms(name)
    return {form for form in forms if form}


def tokens_found(text: str, forms: Set[str]) -> List[str]:
    """Return every form that occurs as a whole token in ``text``."""
    lowered = text.lower()
    return sorted(
        form
        for form in forms
        if re.search(
            r"(?<![a-z0-9])" + re.escape(form) + r"(?![a-z0-9])", lowered
        )
    )


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("yaml_path", help="the schema-v1 tf_roles.yaml")
    args = parser.parse_args()

    entries = read_citations(args.yaml_path)
    instances = [
        (e["tf"], e["organism"], c.split(":", 1)[1])
        for e in entries
        for c in e["citations"]
    ]
    unique_pmids = sorted({pmid for _, _, pmid in instances}, key=int)

    print(f"entries carrying citations   : {len(entries)}")
    print(f"citation instances           : {len(instances)}")
    print(f"unique PMIDs                 : {len(unique_pmids)}")

    records = resolve_pubmed_records(unique_pmids)
    missing = sorted(set(unique_pmids) - set(records), key=int)
    print(f"unique PMIDs with no record  : {len(missing)} {missing}")

    alias_cache: Dict[str, Set[str]] = {}
    matched: List[Dict[str, Any]] = []
    unnamed = 0
    for symbol, organism, pmid in instances:
        if pmid not in records:
            continue
        key = f"{symbol}|{organism}"
        if key not in alias_cache:
            alias_cache[key] = gene_aliases(symbol, organism)
        record = records[pmid]
        found = tokens_found(
            " ".join(
                (record["title"], record["abstract"], record["keywords"], record["mesh"])
            ),
            alias_cache[key],
        )
        if found:
            matched.append(
                {"tf": symbol, "organism": organism, "pmid": pmid,
                 "tokens": found, "title": record["title"]}
            )
        else:
            unnamed += 1

    n_missing_instances = len(instances) - sum(
        1 for _, _, pmid in instances if pmid in records
    )
    print(f"instances on a missing PMID  : {n_missing_instances}")
    print(f"instances naming their gene  : {len(matched)}"
          f" over {len({m['pmid'] for m in matched})} distinct PMIDs")
    print(f"instances NOT naming it      : {unnamed} of {len(instances)}")
    print()
    print("every token match, for inspection:")
    for m in matched:
        print(f"  {m['tf']:<10} {m['organism']:<10} PMID:{m['pmid']:<9}"
              f" tokens={m['tokens']} | {m['title'][:80]}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
