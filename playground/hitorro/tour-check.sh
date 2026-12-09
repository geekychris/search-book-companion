#!/usr/bin/env bash
# Run the tour.md commands against a running playground and check the results it describes.
# Expected counts are for the 47-record corpus/a17/records.ndjson; with another corpus, expect failures
# in the counts but not in the endpoints. Exit status 0 = every check passed.
set -uo pipefail
. "$(dirname "$0")/lib/common.sh"
need curl; need python3
healthy || die "the playground isn't answering at $URL"

PASS=0 FAIL=0
# check NAME PYTHON-EXPR CURL-ARGS... : evaluate EXPR with d = the parsed JSON response
check() {
  local name="$1" expr="$2"; shift 2
  local body; body="$(curl -s -m 60 "$@")"
  if printf '%s' "$body" | python3 -I -c '
import json, sys
d = json.loads(sys.stdin.read())
def ids(d): return [h["document"]["id"]["did"] for h in d["documents"]]
def facet(d, dim): return {v["value"]: v["count"] for v in d["facets"][dim]["values"]}
sys.exit(0 if eval(sys.argv[1]) else 1)' "$expr" 2>/dev/null; then
    PASS=$((PASS + 1)); printf '  ok    %s\n' "$name"
  else
    FAIL=$((FAIL + 1)); printf '  FAIL  %s\n        %s\n' "$name" "$(printf '%s' "$body" | cut -c1-300)"
  fi
}
S=(-G "$URL/api/jvs/search")

echo "1. enrichment and precomputed fields"
check "type a17_record is loaded" 'any(f["fieldPath"]=="components" for f in d)' "$URL/api/jvs/search/fields/a17_record"
check "stored IR-2296@1 has 2 German sentences + NER field" \
  'len(d["document"]["body"]["mls"][0]["segmented"])==2 and "segmented_ner" in d["document"]["body"]["mls"][0]' \
  "$URL/api/jvs/search/doc/a17/IR-2296@1"
check "live German NER marks a person and a location" \
  '"[{Markus&&NE_Person}]" in " ".join(d["enriched"]["body"]["mls"][0]["segmented_ner"]) and "NE_Location" in " ".join(d["enriched"]["body"]["mls"][0]["segmented_ner"])' \
  -X POST "$URL/api/jvs/enrich" -H 'Content-Type: application/json' -d '{"tags":"basic,segmented,ner","json":"{\"type\":\"a17_record\",\"body\":{\"mls\":[{\"lang\":\"de\",\"text\":\"Kaltstartfehler bei Baugruppe A17 nach Standzeit. Der Techniker Markus Weber aus München meldete den Fehler an Siemens.\"}]}}"}'

echo "2. analysis"
check "Kaltstartfehler (de) -> IR-2296@1" 'ids(d)==["IR-2296@1"]' "${S[@]}" --data-urlencode 'q=body.mls.clean:Kaltstartfehler' -d lang=de
check "kalt (de) -> 0, no decompounding" 'd["totalHits"]==0' "${S[@]}" --data-urlencode 'q=body.mls.clean:kalt' -d lang=de
check "Kaltstartheizung (de) -> 2" 'sorted(ids(d))==["IR-2296@1","SB-113@C-de"]' "${S[@]}" --data-urlencode 'q=body.mls.clean:Kaltstartheizung' -d lang=de
check "German terms: kaltstartfehl, no kalt" '"kaltstartfehl" in [t["term"] for t in d["terms"]] and "kalt" not in [t["term"] for t in d["terms"]]' "$URL/api/jvs/viewer/terms/body.mls.clean.text_de_m?limit=200"
check "assemblage (fr) -> IR-2313@1 (elision)" 'ids(d)==["IR-2313@1"]' "${S[@]}" --data-urlencode 'q=body.mls.clean:assemblage' -d lang=fr

echo "3. identifiers"
check "A17-009 unquoted -> 39" 'd["totalHits"]==39' "${S[@]}" --data-urlencode 'q=body.mls.clean:A17-009'
check "\"A17-009\" phrase -> 3" 'd["totalHits"]==3' "${S[@]}" --data-urlencode 'q=body.mls.clean:"A17-009"'
check "components:A17-009 -> 5" 'd["totalHits"]==5' "${S[@]}" --data-urlencode 'q=components.identifier_m:A17-009'
check "A71-004 text -> 19" 'd["totalHits"]==19' "${S[@]}" --data-urlencode 'q=body.mls.clean:A71-004'
check "A71-004 identifier -> 0" 'd["totalHits"]==0' "${S[@]}" --data-urlencode 'q=components.identifier_m:A71-004'
check "standard tokenizer splits A17-004" '[t["term"] for t in d["tokens"]][2:4]==["a17","004"]' \
  -X POST "$URL/api/retrieval/analyzer/analyze" -H 'Content-Type: application/json' -d '{"tokenizer":"standard","filters":["lowercase"],"text":"Replace the A17-004 seal (SB-113 rev C)"}'
check "whitespace tokenizer keeps a17-004" '"a17-004" in [t["term"] for t in d["tokens"]]' \
  -X POST "$URL/api/retrieval/analyzer/analyze" -H 'Content-Type: application/json' -d '{"tokenizer":"whitespace","filters":["lowercase"],"text":"Replace the A17-004 seal (SB-113 rev C)"}'

echo "4. postings"
check "a17 index stats: 47 docs" 'd["numDocs"]==47' "$URL/api/retrieval/viewer/a17/stats"
check "term 004 has docFreq 19" '{t["term"]: t["docFreq"] for t in d["terms"]}.get("004")==19' "$URL/api/retrieval/viewer/a17/terms/body.mls.clean.text_en_m?limit=20"
check "postings for 004: 19 docs with positions" 'd["totalDocsWithTerm"]==19 and d["docs"][0]["positions"]' "$URL/api/retrieval/viewer/a17/postings/body.mls.clean.text_en_m?term=004&limit=5"
check "docId lookup" 'len(d)==1 and "_source" in d[0]["storedFields"]' "$URL/api/retrieval/viewer/a17/documents?start=0&limit=1"

echo "5. lexical ranking"
check "intro question: IR-2291 first, MAN-A12 second, SB-113@C not in top 10" \
  'd["totalHits"]==41 and ids(d)[:2]==["IR-2291@1","MAN-A12@3"] and "SB-113@C" not in ids(d)' \
  "${S[@]}" --data-urlencode 'q=body.mls.clean:(why do a17 units fail in the cold)' -d limit=10

echo "6. identity and keyed fetch"
check "source_id bulletins/SB-113 -> rev B and C" 'sorted(ids(d))==["SB-113@B","SB-113@C"]' "${S[@]}" --data-urlencode 'q=source_id.identifier_s:"bulletins/SB-113"'
check "canonical_id SB-113 -> 3" 'd["totalHits"]==3' "${S[@]}" --data-urlencode 'q=canonical_id.identifier_s:SB-113'
check "fetch a17/SB-113@C" 'd["found"] and d["document"]["status"]=="approved" and "extra" in d["document"]' "$URL/api/jvs/search/doc/a17/SB-113@C"
check "fetch a17/SB-113@B superseded" 'd["found"] and d["document"]["status"]=="superseded"' "$URL/api/jvs/search/doc/a17/SB-113@B"
check "stale price overlay is live at 84.50" 'd["document"]["status"]=="live" and "84.50" in d["document"]["body"]["mls"][0]["text"]' "$URL/api/jvs/search/doc/a17/OV-PRICE-A17-004@2026-03-02"
check "price query finds overlay and SN-2214" '{"OV-PRICE-A17-004@2026-03-02","SN-2214@1"} <= set(ids(d))' "${S[@]}" --data-urlencode 'q=body.mls.clean:(price A17-004 seal)'

echo "7. facets"
check "seal: 14 hits, facets over all of them" \
  'd["totalHits"]==14 and len(d["documents"])==5 and facet(d,"components")=={"A17-004":13,"A17-009":1} and facet(d,"acl_groups")=={"eng-all":12,"contracts-readers":2} and facet(d,"supplier")=={"Kaltwerk":4,"Müller GmbH":1}' \
  "${S[@]}" --data-urlencode 'q=body.mls.clean:seal' --data-urlencode 'facets=record_type,status,components,supplier,acl_groups' -d limit=5

echo "8. access control"
check "no ACL filter: 14, 2 restricted" 'd["totalHits"]==14 and facet(d,"acl_groups").get("contracts-readers")==2' \
  "${S[@]}" --data-urlencode 'q=+body.mls.clean:(seal supplier) +components.identifier_m:A17-004' --data-urlencode 'facets=acl_groups'
check "eng-all filter: 12, none restricted" 'd["totalHits"]==12 and facet(d,"acl_groups")=={"eng-all":12}' \
  "${S[@]}" --data-urlencode 'q=+body.mls.clean:(seal supplier) +components.identifier_m:A17-004 +acl_groups.identifier_m:eng-all' --data-urlencode 'facets=acl_groups'

echo "9. retrieval pipeline"
check "search+fetch+page+facet" \
  'd["success"] and d["totalHits"]==11 and d["documentCount"]==5 and d["stagesUsed"]==["IndexRetriever","DocumentRetriever","PaginationRetriever","FacetRetriever"] and [x["id"]["did"] for x in d["documents"]]==["IR-2291@1","IR-2318@1","IR-2207@1","MAN-A17@7","MAN-A12@3"]' \
  -X POST "$URL/api/retrieval/execute" -H 'Content-Type: application/json' -d '{"indexName":"a17","lang":"en","query":{"search":{"query":"body.mls.clean:(cold soak restart)","limit":20,"facets":["record_type","status"]},"fetch":{"enabled":true},"page":{"rows":5,"page":0}}}'

echo "10. selection by state"
check "approved bulletins -> 3" 'sorted(ids(d))==["SB-113@C","SB-113@C-de","SB-114@A"]' \
  "${S[@]}" --data-urlencode 'q=+record_type.identifier_s:bulletin +status.identifier_s:approved' --data-urlencode 'facets=status,languages'
check "its own vocabulary finds SB-113@C first" 'ids(d)[0]=="SB-113@C"' \
  "${S[@]}" --data-urlencode 'q=+body.mls.clean:(a17 start inhibit low temperature) +status.identifier_s:approved'

echo
echo "$PASS passed, $FAIL failed"
[ "$FAIL" = 0 ]
