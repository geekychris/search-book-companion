"""An agent search loop with budgets, redundancy rejection and a novelty stopping rule.

Chapter: RAG Configurations, Multimodal Retrieval, and Agent Search
Section: RAG as a family of configurations > Search as a tool for agents > The agent loop,
budgets, and stopping rules
Source: book/chapters/ch14-rag-agents.adoc, listing at line 346

No LLM is called. The planner is a deterministic script of search steps, and the search
tool is a small term-overlap search over corpus/a17 that enforces ACL groups inside the
tool. The script shows three behaviours of ``run_agent``: a redundant call is rejected,
two calls in a row with no new IDs stop the loop ("no new evidence"), and a tight call
budget stops it ("budget"). Records are illustrative.

Run: .venv/bin/python examples/ch14-rag-agents/agent_loop.py
"""
import json
import re
from dataclasses import dataclass, field
from pathlib import Path

CORPUS = Path(__file__).resolve().parents[2] / "corpus/a17/records.ndjson"


def run_agent(task, tools, planner, max_calls=8, max_tokens=24000):
    seen_ids, calls, tokens, history = set(), [], 0, []
    while len(calls) < max_calls and tokens < max_tokens:
        step = planner.next(task, history, budget={"calls": max_calls - len(calls),
                                                   "tokens": max_tokens - tokens})
        if step.kind in ("answer", "abstain"):
            return step, {"calls": len(calls), "tokens": tokens}
        key = (step.tool, step.normalized_args())
        if key in {c[0] for c in calls}:
            history.append(("system", "redundant call rejected"))
            continue
        obs = tools[step.tool](**step.args)            # permissions enforced inside the tool
        new = {r["id"] for r in obs["results"]} - seen_ids
        seen_ids |= new
        calls.append((key, len(new)))
        tokens += obs["token_cost"]
        history.append((step, obs))
        if len(calls) >= 2 and calls[-1][1] == 0 and calls[-2][1] == 0:
            return planner.finalize(task, history, reason="no new evidence"), \
                   {"calls": len(calls), "tokens": tokens}
    return planner.finalize(task, history, reason="budget"), {"calls": len(calls), "tokens": tokens}


# ----------------------------------------------------------------- scaffolding
RECORDS = [json.loads(l) for l in CORPUS.open(encoding="utf-8")]
WORD = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*")


def search(query, k=4, groups=("eng-all", "eng-thermal", "eng-a17")):
    """Term-overlap search; ACL filtering happens here, inside the tool."""
    q = set(WORD.findall(query.lower()))
    scored = []
    for r in RECORDS:
        if not set(r["acl"]["groups"]) & set(groups):
            continue
        text = " ".join(list(r["title"].values()) + list(r["body"].values())).lower()
        overlap = len(q & set(WORD.findall(text)))
        if overlap:
            scored.append((-overlap, r["revision_id"], text))
    scored.sort()
    results = [{"id": rid} for _, rid, _ in scored[:k]]
    return {"results": results, "token_cost": sum(len(t.split()) for *_, t in scored[:k])}


@dataclass
class Step:
    kind: str
    tool: str = ""
    args: dict = field(default_factory=dict)
    text: str = ""

    def normalized_args(self):
        return tuple(sorted((k, " ".join(sorted(str(v).lower().split()))) for k, v in self.args.items()))


class ScriptedPlanner:
    """Stand-in for an LLM planner: returns the next scripted step."""

    def __init__(self, queries):
        self.queries = list(queries)

    def next(self, task, history, budget):
        if not self.queries:
            return Step("answer", text="(scripted planner ran out of steps)")
        return Step("call", "search", {"query": self.queries.pop(0)})

    def finalize(self, task, history, reason):
        ids = sorted({r["id"] for h in history if h[0] != "system" for r in h[1]["results"]})
        return Step("answer", text=f"stopped: {reason}; evidence {ids}")


def main():
    task = "approved fix for A17 cold-soak restart failure"
    plan = ["A17 cold soak restart failure", "SB-113 approved pre-warm",
            "restart failure cold soak A17",          # same terms reordered: rejected
            "soak restart",                           # one new ID (IR-3007)
            "cold soak restart", "A17 cold restart"]  # nothing new twice: stop
    step, stats = run_agent(task, {"search": search}, ScriptedPlanner(plan))
    print(step.text)
    print(stats)
    assert step.text.startswith("stopped: no new evidence") and stats["calls"] == 5

    step, stats = run_agent(task, {"search": search}, ScriptedPlanner(plan), max_calls=2)
    print(step.text)
    print(stats)
    assert step.text.startswith("stopped: budget") and stats["calls"] == 2


if __name__ == "__main__":
    main()
