# HiTorro playground

A local, browser-based playground for **HiTorro**, the search engine the book uses as a recurring case
study, preloaded with the book's synthetic **A17 corpus**. It runs the author's public
[`hitorro-jvs-example-springboot`](https://github.com/geekychris/hitorro-jvs-example-springboot) app,
which wraps the HiTorro libraries in a single-page UI and a REST API:

- **JVS types**: the JSON-defined type system. A17 records get their own type,
  [`config/types/a17_record.json`](config/types/a17_record.json).
- **NLP enrichment**: cleaning, sentence segmentation, part-of-speech tagging and named-entity
  recognition as computed fields of every multi-language string. NER uses OpenNLP for English and a
  multilingual ONNX transformer for German and French.
- **Lucene indexing and search**, with type-driven field mapping, per-language analyzers, facets, an
  index viewer (terms, postings, stored documents) and an analyzer-chain builder.
- **The document store** (RocksDB, keyed `a17/<revision_id>`) and the **`hitorro-retrieval` pipeline**
  (search → fetch → fix-up → paginate → facet).

Then work through **[tour.md](tour.md)**: ten exercises tied to the book's chapters.

## Requirements

Use one of these two routes:

| Route  | Needs                                                                   | First start                                  | Later starts |
|--------|-------------------------------------------------------------------------|----------------------------------------------|--------------|
| Native | Java 21+, Maven 3.9+, git, curl, python3 (any 3.x, standard library only) | ~1.5 min (downloads ~730 MB, then builds)   | ~15 s        |
| Docker | Docker with Compose v2                                                  | ~3.5 min (image build) + ~10 s               | ~10 s        |

Timings are from a fast connection on an Apple Silicon Mac. Disk use: about 1.1 GB under `.work/`
(native) or a 1.8 GB image (Docker). The app needs about 1–2 GB of RAM.

## Start

**Native**, from this directory (`playground/hitorro/`):

```bash
./run.sh
```

`run.sh` does the following:

1. Fetches the pinned sources (`get.sh`).
2. Builds the app against the pinned HiTorro jars into an isolated Maven repository (`.work/m2`).
3. Starts the app on `127.0.0.1:8080` and waits until it is healthy.
4. Loads A17 (`load-a17.sh`) and prints the URL.

Run it again and it reuses everything. If the app is already running, it just prints the URL.

**Docker:**

```bash
docker compose up --build        # add -d to run it in the background
```

The image does the same fetch and build inside Docker, so you don't need Java locally. On start the
container loads `corpus/a17/records.ndjson` (mounted read-only) and logs
`HiTorro playground ready: http://127.0.0.1:8080/`.

Open **http://127.0.0.1:8080/** in a browser. Then run `./tour-check.sh`, which runs every tour command
and checks the results (32 checks).

### Reloading A17

```bash
./load-a17.sh                       # corpus/a17/records.ndjson (falls back to fixtures/a17-sample.ndjson)
./load-a17.sh my-records.ndjson     # any file of A17-shaped records
```

It works for both routes. With Docker, it pipes the records into the container. Loading replaces
both indexes. The loader:

1. Converts each record to a JVS document (`lib/a17_to_jvs.py`).
2. Makes the result the Search tab's dataset and indexes it with enrichment
   (`POST /api/jvs/search/index`).
3. Creates the retrieval index `a17` and indexes the same documents into it
   (`POST /api/retrieval/indexes/a17/documents`).

Mapping, in short:

- `id.did` is set to `revision_id`. `source_id` is a location and repeats across revisions.
- `title` and `body` become multi-language strings.
- The record's `type` becomes `record_type`.
- Identifiers (`components`, `assemblies`, `canonical_id`, `status`, `acl.groups`, ...) become
  untokenized identifier fields.
- `department` and `classification` are filled with the record type and status, so the UI's facet
  boxes work.
- Unknown fields are kept, unindexed, under `extra`.

Settings:

- `A17_ENRICH_TAGS` sets the enrichment groups (default `basic,segmented,ner`). Set it to empty for
  none, which is much faster on a large corpus.

## Ports and settings

| What                         | Default                       | Change with                                              |
|------------------------------|-------------------------------|----------------------------------------------------------|
| Web UI and REST API          | `http://127.0.0.1:8080`       | `HITORRO_PORT=9090 ./run.sh` (also used by `docker compose`, `load-a17.sh`, `stop.sh`) |
| Multilingual NER model       | downloaded (~280 MB)          | `HITORRO_NER_ONNX=0` skips it; German and French NER fields stay unmarked |
| Enrichment at load           | `basic,segmented,ner`         | `A17_ENRICH_TAGS`                                        |
| JVM options                  | none (Docker: `-Xmx2g`)       | `JAVA_OPTS`                                              |
| Maven repository (native)    | `.work/m2` (isolated)         | `HITORRO_M2=~/.m2/repository` to share yours             |
| Translation (optional)       | Ollama at `localhost:11434`   | `OLLAMA_URL`; the tour doesn't need it                   |

No other ports are opened. The app bundles telnet and SSH server libraries, but this app never
starts them.

## Stopping

```bash
./stop.sh            # stops the native process and/or the Docker service
./stop.sh --clean    # also deletes runtime state (.work/runtime, .work/logs); keeps sources and build
docker compose down  # Docker only
```

The Lucene indexes are in memory, so they disappear when the app stops, and every start reloads A17.
The RocksDB document stores (`.work/runtime/data/kvstore`, `retrieval-kvstore`) persist. To start
completely clean, delete `.work/` (native) or run `docker compose down` and then
`docker compose up --build` (Docker).

## What is pinned

[`versions.env`](versions.env) records every pin. `get.sh` checks out exactly those commits, shallow
and sparse:

| Source | Pin | Notes |
|--------|-----|-------|
| `geekychris/hitorro-jvs-example-springboot` | `9157f69` (2026-12) | Spring Boot 4.1.3, the playground app |
| `geekychris/hitorro-all` | `e98e0f3` | only `config/` and the NLP data it needs (~110 MB of 590 MB) |
| `geekychris/hitorro-maven` | `c9ef6b8` | published jars: hitorro-core and jsontypesystem 4.1.1, index 4.1.0, the rest 4.0.0 |
| `tjruesch/xlm-roberta-base-ner-hrl-onnx` (Hugging Face) | `c460d3b`, SHA-256 checked | int8 ONNX export of `Davlan/xlm-roberta-base-ner-hrl` |

The app's own `pom.xml` points at hitorro-maven's moving `main` branch.
[`maven/settings.xml`](maven/settings.xml) mirrors that repository id to the pinned commit, so a
build is reproducible. Nothing in the HiTorro family is built from source: every `com.hitorro`
dependency comes from published jars.

To move to newer upstream code, change the SHAs in `versions.env` and run `./run.sh --rebuild`, or
`docker compose build`.

## Layout

```
playground/hitorro/
  run.sh  stop.sh  get.sh  load-a17.sh  tour-check.sh
  versions.env              pins
  tour.md                   the exercises
  config/types/a17_record.json
  lib/a17_to_jvs.py         A17 record -> JVS document converter (stdlib only)
  lib/common.sh             shared paths and helpers
  maven/settings.xml        pins hitorro-maven
  fixtures/a17-sample.ndjson  8 A17-shaped records, used when corpus/a17/records.ndjson is missing
  Dockerfile  compose.yaml  docker/entrypoint.sh
  .work/                    (gitignored) sources, Maven repo, build, HT_BIN, models, runtime, logs
```

`HT_BIN`, the directory HiTorro reads its config and NLP models from, is assembled at
`.work/ht_bin`. It contains hitorro-all's `config/`, overlaid with the app's type and index config
and the A17 type, plus `data/`: the OpenNLP models, language tables and the ONNX model. The server
runs with `.work/runtime` as its working directory.

## Troubleshooting

- **`port 8080 is in use`.** Something else is listening there, perhaps the Docker playground.
  Stop it with `./stop.sh`, or use `HITORRO_PORT=9090 ./run.sh`.
- **`Java 21 or later is required`.** `java -version` must report 21+. Point `JAVA_HOME` and `PATH`
  at a JDK 21, or use Docker.
- **The build fails resolving `com.hitorro:*`.** The jars come from `raw.githubusercontent.com`
  (hitorro-maven). Check that you can reach GitHub, then rerun. The log is in `.work/logs/build.log`.
- **`type system not initialised` or no A17 fields in Type Explorer.** HT_BIN is incomplete. Rerun
  `./get.sh --force`.
- **German or French `segmented_ner` is unmarked.** The ONNX model is missing (`HITORRO_NER_ONNX=0`, or
  the download failed). Run `./get.sh` and restart. In the log, look for
  `ONNX NER model not found ... DL NER disabled`.
- **Search returns `Index not created`.** The app was restarted without a load. Run `./load-a17.sh`.
- **A query on `components:A17-004` returns 0 hits.** Identifier fields need their physical names:
  `components.identifier_m:A17-004`. Only text paths like `body.mls.clean` are resolved for you. See
  `curl 127.0.0.1:8080/api/jvs/search/fields/a17_record`.
- **A keyed fetch returns a record that is no longer in the corpus.** The RocksDB stores aren't
  cleared on reload (there is no delete endpoint). Run `./stop.sh --clean`, then `./run.sh`.
- **The log is noisy.** OpenNLP's XML warnings are silenced, but expect a CoreML/ONNX Runtime notice on
  macOS and Lucene's "vector incubator module" notice. Both are harmless. Logs: `.work/logs/app.log`,
  or `docker compose logs`.

## Known limitations (upstream)

These are worked around here or documented in the tour. They would need fixing upstream.

- **Search tab is fixed to a file and a type.** The Simple Search index always reads
  `data/demo-documents.ndjson` from the working directory and maps it with `demo_document`. The loader
  therefore writes A17 there, and `a17_record` extends `demo_document`. Indexing uses each document's
  own type, so the A17 fields are still indexed. This replaces the app's 10-document demo set; a copy
  is kept in `.work/runtime/data/upstream-demo-documents.ndjson`.
- **Postings work only for retrieval indexes.** `/api/jvs/viewer` has no `postings` endpoint, so
  clicking a term with *Simple Search (documents)* selected returns 404. Select `a17` instead.
- **Identifier fields need physical names.** The query parser resolves text paths
  (`body.mls.clean`) but not identifier paths (`components` → `components.identifier_m`). An
  unresolved field silently matches nothing.
- **The retrieval "remote transport" toggle assumes port 8080.** It calls `localhost:8080`, so it only
  works on the default port.
- **ONNX setup upstream needs Python and PyTorch.** hitorro-all's `download-onnx-models.sh` exports
  the model locally (~1 GB). This playground downloads a published ONNX export by checksum instead.

## Security

The app is a developer playground with **no authentication and no authorisation** on any endpoint.
Treat it as a local tool:

- It binds to **127.0.0.1 only**: natively through `-Dserver.address=127.0.0.1`, and in Docker by
  publishing on `127.0.0.1:8080`. Don't set `HITORRO_BIND=0.0.0.0` or change the Compose port to
  `0.0.0.0`.
- Some endpoints touch the file system. **Git Tools** (`/api/gittools/scan`) scans and tags git
  repositories under any path you give it; the UI pre-fills the scan root with `/Users/chris`. The
  **NDJSON Pipeline** endpoints write files into the working directory. When run natively these
  endpoints act as your user, on your files.
- The A17 corpus is synthetic and illustrative. Don't load confidential documents: the ACL fields are
  only data here, and nothing enforces them (see tour exercise 8).
- The sibling app `hitorro-example-springboot` (not used here) also exposes an H2 console, a telnet
  command shell on port 5050 and crawl endpoints, with security off. If you run it, keep it on
  loopback too.
- Fetches use public GitHub and Hugging Face URLs over HTTPS. The NER model and tokenizer are
  checked against SHA-256 digests. The HiTorro jars aren't signed or checksummed upstream: the
  pinned commit fixes their content, but nothing verifies them.
