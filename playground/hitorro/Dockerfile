# syntax=docker/dockerfile:1.7
# HiTorro playground image: the pinned hitorro-jvs-example-springboot app, HT_BIN (config + NLP data
# + multilingual NER model) and the A17 loader. Built and run by compose.yaml; see README.md.

# ---- build: fetch pinned sources with get.sh, build the app against the pinned hitorro-maven ----
FROM maven:3.9.9-eclipse-temurin-21 AS build
RUN apt-get update && apt-get install -y --no-install-recommends git python3 \
 && rm -rf /var/lib/apt/lists/*
WORKDIR /pg
COPY versions.env get.sh ./
COPY lib/common.sh lib/
COPY maven/ maven/
ARG HITORRO_NER_ONNX=1
RUN HITORRO_WORK=/work HITORRO_NER_ONNX=${HITORRO_NER_ONNX} ./get.sh
RUN --mount=type=cache,target=/root/.m2 \
    cd /work/src/hitorro-jvs-example-springboot \
 && mvn -B -q -s /work/settings.pinned.xml -DskipTests package \
 && cp target/hitorro-jsontypesystem-example-springboot-1.0.0.jar /work/app.jar
# HT_BIN holds relative symlinks into the hitorro-all checkout; copy them as real files.
RUN cp -RL /work/ht_bin /opt/ht_bin \
 && cp /work/src/hitorro-jvs-example-springboot/data/demo-documents.ndjson /opt/upstream-demo-documents.ndjson

# ---- runtime ----
FROM eclipse-temurin:21-jre
RUN apt-get update && apt-get install -y --no-install-recommends python3-minimal curl \
 && rm -rf /var/lib/apt/lists/* \
 && useradd --create-home --uid 10001 hitorro \
 && mkdir -p /app/runtime/data /app/work && chown -R hitorro:hitorro /app
COPY --from=build /opt/ht_bin /opt/ht_bin
COPY config/types/ /opt/ht_bin/config/types/
COPY --from=build /work/app.jar /opt/app/app.jar
COPY --from=build /opt/upstream-demo-documents.ndjson /opt/app/upstream-demo-documents.ndjson
COPY versions.env load-a17.sh /opt/playground/
COPY lib/ /opt/playground/lib/
COPY fixtures/ /opt/playground/fixtures/
COPY docker/entrypoint.sh /opt/playground/docker/entrypoint.sh

ENV HT_BIN=/opt/ht_bin \
    HITORRO_RUNTIME=/app/runtime \
    HITORRO_WORK=/app/work \
    HITORRO_IN_CONTAINER=1 \
    HITORRO_PORT=8080
USER hitorro
WORKDIR /app/runtime
EXPOSE 8080
HEALTHCHECK --interval=10s --timeout=5s --start-period=120s --retries=3 \
  CMD curl -sf http://127.0.0.1:8080/api/jvs/status || exit 1
ENTRYPOINT ["/opt/playground/docker/entrypoint.sh"]
