# HiTorro playground tour

Ten short exercises that use HiTorro, the book's case-study engine, on the A17 corpus. Each one names
the chapters it belongs to and gives the UI steps, an equivalent `curl` command and what you should see.

Start the playground first (`./run.sh`, or `docker compose up --build`; see [README.md](README.md)).
The commands assume the default address:

```bash
B=http://127.0.0.1:8080
```

`curl` output is JSON. Pipe it through `jq` or `python3 -m json.tool` to read it. The counts below are
for the 47-record `corpus/a17/records.ndjson` with the default enrichment (`basic,segmented,ner`) and
the multilingual NER model installed. If the corpus changes, the counts change, but the patterns
shouldn't. `./tour-check.sh` runs every command here and checks the results.

**How documents are keyed.** Every A17 record becomes a JVS document of type `a17_record`, with
`id.domain = "a17"` and `id.did = revision_id` (for example `SB-113@C`). `source_id` is not unique: it
is where a record came from, and SB-113 rev B and rev C share `bulletins/SB-113` (see exercise 6).

**Two indexes hold the same 47 documents.** `documents` is used by the **Search → Simple Search** tab
and `/api/jvs/search`. `a17` is a `hitorro-retrieval` index used by **Search → Object Retrieval**, by
`/api/retrieval/...` and, when you select it, by the **Index Viewer**. Both are in memory. Their full
documents are also in RocksDB.

**Query syntax.** This is Lucene query syntax. HiTorro resolves logical text paths per language:
`body.mls.clean:seal` with `lang=en` searches the physical field `body.mls.clean.text_en_m`.
Identifier fields need their physical names: `components.identifier_m`, `status.identifier_s`,
`record_type.identifier_s`, `canonical_id.identifier_s`, `source_id.identifier_s`,
`acl_groups.identifier_m`, and so on. `curl $B/api/jvs/search/fields/a17_record` lists them.

---

## 1. Type, enrichment and precomputed fields: the German cold-start report

*Chapters: ch01 (record shape, enrichment at ingestion), ch02 (enrichment), ch09 (precompute).*

IR-2296 is the German incident report from the introduction (D5): *Kaltstartfehler bei Baugruppe A17
nach Standzeit*.

**UI.** Open **Type Explorer** and pick `a17_record`. You'll see the A17 fields (identifiers indexed
with method `identifier`) on top of `demo_document` and `sysobject`. `title` and `body` are `core_mls`:
multi-language strings whose elements carry dynamic fields (`clean`, `segmented`, `segmented_ner`, ...).

**Fetch the stored, precomputed document** (enriched once, at load time):

```bash
curl -s $B/api/jvs/search/doc/a17/IR-2296@1
```

In `document.body.mls[0]` (`lang: "de"`) you'll see:

- `segmented`: **two** sentences, `"Störungsbericht IR-2296."` and one that runs from *Kaltstartfehler*
  to *nicht.* The German sentence model took the `C.` in "minus 29 C. Die Kaltstartheizung ..." for an
  abbreviation and didn't split there. That is a real segmentation error, in the kind of text the
  book warns about.
- `segmented_span`: the character offsets of those sentences (ch09 uses them to map hits to snippets).
- `segmented_ner`: the same sentences with entity markup. This report names no people, places or
  organisations, so nothing is marked up.

**Enrich live** with a sentence that does name some. In **Enrich & NLP**, paste this document, tick
`basic`, `segmented` and `ner`, and click **Enrich**. Or use curl:

```bash
curl -s -X POST $B/api/jvs/enrich -H 'Content-Type: application/json' -d '{
  "tags": "basic,segmented,ner",
  "json": "{\"type\":\"a17_record\",\"body\":{\"mls\":[{\"lang\":\"de\",\"text\":\"Kaltstartfehler bei Baugruppe A17 nach Standzeit. Der Techniker Markus Weber aus München meldete den Fehler an Siemens.\"}]}}"
}'
```

In `enriched.body.mls[0].segmented_ner` you should see markup like
`[{Markus&&NE_Person}] [{Weber&&NE_Person}]` and `[{München&&NE_Location}]`. German has no OpenNLP NER
model, so this comes from the multilingual ONNX transformer. Loading A17 already warmed the model, so
the call takes milliseconds; on a fresh server the first German enrichment takes a few seconds. Watch
for its errors: it tags *Baugruppe* ("assembly") as an organisation.

*What to notice (ch09):* the stored document comes back with every derived field already present, and
no model runs at fetch time. Live enrichment pays for model loading and inference on every call. Precomputing at ingestion moves
that cost off the query path. Without the ONNX model (`HITORRO_NER_ONNX=0`), German and French
`segmented_ner` stays unmarked, and English still works through OpenNLP.

## 2. Analysis: German compounds, stemming and French elision

*Chapter: ch02 (linguistic analysis). Introduction: why D5 is invisible to sparse retrieval.*

**UI.** Go to **Search → Simple Search**, set **Language** to `de` and search
`body.mls.clean:Kaltstartfehler`, then `body.mls.clean:kalt`.

```bash
curl -s -G $B/api/jvs/search --data-urlencode 'q=body.mls.clean:Kaltstartfehler' -d lang=de
curl -s -G $B/api/jvs/search --data-urlencode 'q=body.mls.clean:kalt' -d lang=de
curl -s -G $B/api/jvs/search --data-urlencode 'q=body.mls.clean:Kaltstartheizung' -d lang=de
```

You should get 1 hit (IR-2296@1), then **0**, then 2 (IR-2296@1 and SB-113@C-de). The German analyzer
stems and folds umlauts but doesn't split compounds, so *kalt* never matches *Kaltstartfehler*. This is
the introduction's point about D5. Look at the indexed terms:

```bash
curl -s "$B/api/jvs/viewer/terms/body.mls.clean.text_de_m?limit=100"
```

You'll find `kaltstartfehl` (stemmed), `kaltstartheizung`, `lagerdichtung` and `ruckschlagventil` (umlaut
folded), and no `kalt`, `start` or `fehler`. Language selects the field: an English query (`lang=en`) never
reaches the German report at all.

French elision is handled. This finds IR-2313@1, whose text says *l’assemblage*:

```bash
curl -s -G $B/api/jvs/search --data-urlencode 'q=body.mls.clean:assemblage' -d lang=fr
```

## 3. Protecting identifiers: A17-009 and A71-004

*Chapters: ch02 (identifiers), ch03.*

The text analyzer splits `A17-009` into `a17` and `009`. Compare:

```bash
curl -s -G $B/api/jvs/search --data-urlencode 'q=body.mls.clean:A17-009'     # 39 hits
curl -s -G $B/api/jvs/search --data-urlencode 'q=body.mls.clean:"A17-009"'   # 3 hits
curl -s -G $B/api/jvs/search --data-urlencode 'q=components.identifier_m:A17-009'  # 5 hits
```

- Unquoted, it is `a17 OR 009`. That gives 39 hits, most of them about other A17 parts.
- Quoted, it becomes a phrase: the 3 English documents that write the identifier in their text.
- The identifier field `components` is indexed untokenized (method `identifier` in `a17_record.json`).
  It returns the 5 records that the corpus links to A17-009, whatever language their text is in.

Now the transposed identifier from the query set (q13):

```bash
curl -s -G $B/api/jvs/search --data-urlencode 'q=body.mls.clean:A71-004'        # 19 hits
curl -s -G $B/api/jvs/search --data-urlencode 'q=components.identifier_m:A71-004' # 0 hits
```

The text field "recovers" from the typo only because `004` survives tokenization. That is luck, not
fuzzy matching. The identifier field is exact: 0 hits. A system that wants both needs an identifier
analyzer plus deliberate fuzzy matching or a did-you-mean step (ch10's string comparison).

**UI.** In **Index Viewer**, scroll to **Analyzer Chain Builder**. Analyze
`Replace the A17-004 seal (SB-113 rev C)` with tokenizer `standard` and filter `lowercase`, then with
tokenizer `whitespace`. `standard` gives `a17`, `004`, `sb`, `113`. `whitespace` keeps `a17-004`.
Over curl:

```bash
curl -s -X POST $B/api/retrieval/analyzer/analyze -H 'Content-Type: application/json' \
  -d '{"tokenizer":"standard","filters":["lowercase"],"text":"Replace the A17-004 seal (SB-113 rev C)"}'
```

## 4. Postings, positions and term statistics

*Chapters: ch03 (positional postings), ch04 (index construction), appendix C.*

**UI.** Open **Index Viewer**, choose `a17 (47 docs)` under **Select Index**, and click **Index Stats**
and then **List Fields**. In **Term Browser**, enter the field `body.mls.clean.text_en_m` and click
**Browse Terms**. Click the term `004` to see its postings.

```bash
curl -s $B/api/retrieval/viewer/a17/stats
curl -s "$B/api/retrieval/viewer/a17/terms/body.mls.clean.text_en_m?limit=20"
curl -s "$B/api/retrieval/viewer/a17/postings/body.mls.clean.text_en_m?term=004&limit=5"
```

`stats` shows `numDocs: 47`. The term list starts with the number fragments that tokenization cut out
of identifiers (`0031`, `004` with `docFreq` 19, `0045`, `009`, ..., each with `docFreq` and
`totalTermFreq`). Below it come stemmed English terms such as `fail` and `februari`. The
postings for `004` show `totalDocsWithTerm: 19`. For each document they give its Lucene `docId`, `freq`,
and the token `positions`, which phrase queries such as `"A17-004"` need. Map a `docId` back to a
document with `curl -s "$B/api/retrieval/viewer/a17/documents?start=<docId>&limit=1"`.

Postings are only available for retrieval indexes. Choosing **Simple Search (documents)** gives terms
but no postings (see README, *Known limitations*).

## 5. Lexical ranking: the introduction's question

*Chapters: introduction (Era 1), ch04 (BM25).*

```bash
curl -s -G $B/api/jvs/search --data-urlencode 'q=body.mls.clean:(why do a17 units fail in the cold)' -d limit=10
```

You'll get 41 hits. IR-2291@1 (the report that coins *cold-soak restart*) ranks first, and MAN-A12@3,
the wrong assembly's *cold weather* manual, ranks second. The approved fix, **SB-113@C, isn't in the top
10**: it says "start inhibit at low ambient temperature" and never "cold" or "fail". The German report
can't match an English query at all. This is the introduction's sparse-retrieval failure, reproduced.
Every `_score` here is BM25 and can be explained term by term.

## 6. Identity, revisions and keyed fetch

*Chapters: ch01 (identity vs. location), ch09 (fetch by key), ch08 (stale overlays).*

```bash
curl -s -G $B/api/jvs/search --data-urlencode 'q=source_id.identifier_s:"bulletins/SB-113"'  # 2: rev B and rev C
curl -s -G $B/api/jvs/search --data-urlencode 'q=canonical_id.identifier_s:SB-113'           # 3: + the German copy
curl -s $B/api/jvs/search/doc/a17/SB-113@C          # keyed fetch from RocksDB
curl -s $B/api/jvs/search/doc/a17/SB-113@B
```

- `source_id` is a *location*, and both revisions were published there. Keying documents by it would
  have silently overwritten rev B with rev C, which is what happens when identity and location are
  conflated (ch01).
- `canonical_id` names the *work*. Its three revisions differ in `status` (`superseded`, `approved`)
  and `languages`. `SB-113@C-de` carries `duplicate_of: ["SB-113@C"]`, so it shouldn't count as
  independent evidence.
- The keyed fetch returns the full stored document: the original fields, the enrichment, and `extra`
  (checksum, parser version, notes) that the converter preserved without indexing. Search for ids, then
  fetch documents by key. That is the ch09 split between match and fetch.

Stale overlay (ch08): fetch `$B/api/jvs/search/doc/a17/OV-PRICE-A17-004@2026-03-02`. It is `live` and
still says $84.50, although supplier notice `SN-2214@1` set $91.20 from 2026-10-01. Search
`body.mls.clean:(price A17-004 seal)` to see both.

## 7. Facets

*Chapters: appendix C (facets), ch11 (exploring results).*

**UI.** In **Search → Simple Search**, search `body.mls.clean:seal`. The facet panel shows
`department` (the record type) and `classification` (the record status). The A17 converter fills those
two `demo_document` fields so the UI's built-in facet checkboxes work. Click a value to filter.

Any identifier field can be a facet dimension over REST:

```bash
curl -s -G $B/api/jvs/search --data-urlencode 'q=body.mls.clean:seal' \
  --data-urlencode 'facets=record_type,status,components,supplier,acl_groups' -d limit=5
```

You'll get 14 hits, with facet counts computed over all of them, not just the 5 returned:
`components` A17-004 13, A17-009 1. `supplier` Kaltwerk 4, Müller GmbH 1. `acl_groups` eng-all 12,
contracts-readers 2. `status` released 10, executed 2, superseded 1, live 1. Facet counts over the
full match set are what make "2 restricted contracts" visible, which leads to the next exercise.

## 8. Access control as a filter

*Chapters: ch08 and "Searching Confidential Content" (document-level security).*

Query q07, *who supplies the A17-004 seal*, run first for a reader who may see everything, then for a
member of `eng-all` only:

```bash
curl -s -G $B/api/jvs/search \
  --data-urlencode 'q=+body.mls.clean:(seal supplier) +components.identifier_m:A17-004' \
  --data-urlencode 'facets=acl_groups'
curl -s -G $B/api/jvs/search \
  --data-urlencode 'q=+body.mls.clean:(seal supplier) +components.identifier_m:A17-004 +acl_groups.identifier_m:eng-all' \
  --data-urlencode 'facets=acl_groups'
```

The first query returns 14 hits, including the two `contracts-readers` contracts (C-2291 says *why*
the low-temperature elastomer was abandoned). The second returns 12, and the facet no longer reveals
that restricted documents exist. The playground has no users: the filter is a clause you add yourself.
A real system derives it from the caller's groups on the server and never trusts the client to add it.
Also notice that the facet counts in the first query leak the existence of restricted contracts, even
if the results were redacted.

## 9. The retrieval pipeline: search, fetch, paginate, facet

*Chapters: ch09 (match, fetch, enrich, stream), ch06 (the pipeline as an executable plan).*

**UI.** In **Search → Object Retrieval**, the `a17` index is listed under **Active Indexes** and the
KVStore is enabled. Build a query and run it with fetch and pagination switched on.

```bash
curl -s -X POST $B/api/retrieval/execute -H 'Content-Type: application/json' -d '{
  "indexName": "a17", "lang": "en",
  "query": {
    "search": {"query": "body.mls.clean:(cold soak restart)", "limit": 20, "facets": ["record_type","status"]},
    "fetch":  {"enabled": true},
    "page":   {"rows": 5, "page": 0}
  }}'
```

You should see `totalHits: 11` and `documentCount: 5` (one page), and
`stagesUsed: ["IndexRetriever", "DocumentRetriever", "PaginationRetriever", "FacetRetriever"]`. The
first page is IR-2291@1, IR-2318@1, IR-2207@1, MAN-A17@7, MAN-A12@3. `aggregates` holds a `summary`
and the facets. Each stage takes part only if its section is present in the query: remove `fetch` and
the documents come from the index's stored `_source`. Add `"fixup": {"tags": ["ner"]}` and enrichment
runs at query time instead (compare with exercise 1). The streaming variant `POST
$B/api/retrieval/execute/stream` returns the same results as NDJSON, documents first and aggregates
at the tail (ch09, appendix D).

## 10. Selection by state: approved bulletins only

*Chapters: ch06 (filters in query modulation), ch08 (live state), ch14 (grounding answers in the
current fix).*

```bash
curl -s -G $B/api/jvs/search \
  --data-urlencode 'q=+record_type.identifier_s:bulletin +status.identifier_s:approved' \
  --data-urlencode 'facets=status,languages'
```

There are 3 hits: SB-113@C, its German copy SB-113@C-de, and SB-114@A. The superseded rev B is gone,
even though it "carries most historical clicks" (see its `clicks_90d`). Now combine the filter with
exercise 5's question:

```bash
curl -s -G $B/api/jvs/search \
  --data-urlencode 'q=+body.mls.clean:(a17 start inhibit low temperature) +status.identifier_s:approved'
```

SB-113@C ranks first, but only because the query used *its* vocabulary. Bridging "fail in the cold"
to "start inhibit at low ambient temperature" is what ch05 (dense and hybrid retrieval) and ch06
(query modulation) are for. This playground doesn't do that, and the gap is the lesson.

---

**Optional: translation.** With [Ollama](https://ollama.com) running locally (`ollama pull llama3.2`),
the **Translation** tab and the **Translate to** boxes on the Search tab add machine-translated MLS
entries before enrichment. Natively the app uses `http://localhost:11434`. In Docker it uses
`host.docker.internal:11434`. The tour doesn't depend on it.
