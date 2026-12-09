# The A17 corpus

Everything in this directory is **illustrative**. The records are invented for the book
*Search, Discovery, and Answers*, so that the running investigation ("Why do A17 units fail
in the cold?") can be reproduced by hand and in code. None of it describes real equipment,
suppliers, contracts or prices. Every record has `"illustrative": true`.

The book's companion chapter (`book/chapters/companion.adoc`) plans a hand-checked set of
about 400 records plus a generated performance fixture. This is the first, smaller version:
47 records built by hand around the identifiers and failure cases that the chapters use.

## Files

| File | Format | Contents |
|---|---|---|
| `a17/records.ndjson` | One JSON object per line | 47 records (13 incident reports, 7 manuals or manual sections, 6 bulletin revisions, 5 parts, 4 supplier notices, 4 contracts, 3 datasheets, 2 price notices, 2 catalogue pages, 1 price overlay) |
| `a17/queries.jsonl` | One JSON object per line | 14 queries: `id`, `text`, `intent`, `slices`, `answer_type` |
| `a17/qrels.txt` | TREC: `query_id 0 doc_id grade` | 93 graded judgments, grades 0 to 4 (bad, fair, good, excellent, perfect). `doc_id` is the record's `revision_id` |

## Record shape

The fields follow the companion chapter's record shape:

`source_id`, `canonical_id`, `revision_id`, `type`, `status`, `supersedes`, `valid_from`,
`valid_to`, `assemblies`, `components`, `title {en, de?, fr?}`, `body {en?, de?, fr?}`,
`acl {groups}`, `checksum`, `fetched_at`, `parser_version`, `enricher_version`.

`checksum` is a real SHA-256 over the canonical JSON of `{"title", "body"}` (sorted keys,
UTF-8), so it can be checked (`tests/test_corpus.py` does). Some records carry extra fields
that a failure case needs: `clicks_90d`, `duplicate_of`, `conflicts_with`, `prices`, `price`,
`supplier`, `site`, `materials`, `parse_errors`, and a free-text `note` explaining the
record's role.

Documents are identified by `revision_id` (`SB-113@C`) and grouped by `canonical_id`
(`SB-113`). Records without revisions use `@1`.

## Failure cases

| Case | Records | Chapters |
|---|---|---|
| Superseded revision vs approved revision with zero clicks | `SB-113@B` (superseded, `valid_to` 2026-02-10, 412 clicks) and `SB-113@C` (approved, `supersedes` B, 0 clicks, never says "cold" or "fail") | Introduction, ch07, ch13, ch17 |
| German compound | `IR-2296@1` "Kaltstartfehler bei Baugruppe A17 nach Standzeit" (the introduction's D5), also "Kaltstartheizung", "Lagerdichtung" | Introduction, ch02 |
| French elision | `IR-2313@1` "Redémarrage de l’assemblage A17 : joints et roulements", `MAN-A17-fr@7` | ch02 |
| Duplicate translated bulletin | `SB-113@C-de`, a separately published German translation of `SB-113@C` (`duplicate_of`) | ch01 |
| Restricted supplier contract | `C-2291`, `C-2294`, `C-2307` (Kaltwerk) and `C-2301` (Nordtherm), readable only by `contracts-readers` | ch08, ch08b |
| Conflicting incident reports | `IR-2305` (seal leakage) vs `IR-2310` (relay icing); `IR-1870` (firmware watchdog, pre-teardown) vs `IR-2291` (start inhibit, after teardown) | ch13, ch14 |
| Stale price overlay | `OV-PRICE-A17-004@2026-03-02` still serves $84.50 although `SN-2214` sets $91.20 from 2026-10-01 | ch03, ch08 |
| Malformed PDF | `SB-117@A`, quarantined with `parse_errors` | ch01 |
| Wrong assembly, similar words | `MAN-A12@3` (the introduction's D4), `CAT-A12-019@1` | Introduction, appendix E |
| Near-identical identifiers | `A17-004` and `A17-040` part records | ch05, ch06 |
| Template sibling | `SB-114@A` shares boilerplate with SB-113 | ch01 |
| Late-arriving event | `IR-3007@1` (event day 21, fetched day 26) | ch10 |
| Unanswerable question | No bulletin addresses `A17-009` (query `q09`) | ch13, ch16 |

ACL groups: most records are readable by `eng-all`; the A17 maintenance manual and its
translations by `eng-thermal`; contracts by `contracts-readers`. The reference engine
expands nested groups as in chapter 8 (`eng-a17` is in `eng-thermal`, which is in `eng-all`).

## Where the corpus departs from the book

The book's illustrations are written chapter by chapter and do not always agree with each
other, so the corpus has to pick one version:

* **SB-113 revision C's text.** The introduction says rev C "never uses the words _cold_ or
  _fail_", while chapter 1's shingling example gives a rev C procedure line containing "cold
  soak below minus 20 c". The corpus follows the introduction; the shingling example keeps
  its own two lines.
* **Scores, ranks and table values** in the chapters (BM25 scores, cosines, shard merge
  scores) are illustrative numbers for the worked examples. The examples in `examples/`
  reproduce them from the book's stated inputs, not from this corpus. Running `sdabook
  search` over this corpus gives different, real numbers.
* **The German report's identifier** is not given in the book; the corpus calls it
  `IR-2296`. The French report is `IR-2313`, and the second Kaltwerk price notice is
  `SN-2214`; neither ID appears in the book.
* **Grades.** Appendix E's R/P/N judgments map to grades 3–4 (R) and 0 (N). Other grades
  are the corpus author's, consistent with the book's statements about which records are
  relevant.

## Using it

```sh
sdabook analyze --lang fr "Redémarrage de l’assemblage A17"
sdabook search "Why do A17 units fail in the cold?" --explain
sdabook search "A17-004 seal supplier" --groups eng-a17,contracts-readers
sdabook search "SB-113" --current --as-of 2026-12-01
sdabook dump-postings kaltstartheizung
```

From Python: `sdabook.load_records()`, `sdabook.load_queries()`, `sdabook.load_qrels()`.
