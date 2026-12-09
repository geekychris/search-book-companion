"""A layered intent router: rules first, then a classifier with a confidence threshold.

Chapter: RAG Configurations, Multimodal Retrieval, and Agent Search
Section: RAG as a family of configurations > Intent routing: deciding what to return >
Implementing the router
Source: book/chapters/ch14-rag-agents.adoc, listing at line 143

The classifier is a deterministic keyword stub standing in for a trained intent model
(no model is called). Prints the routing decision and its reason for one A17 question
per branch of the book's router figure. Questions are illustrative.

Run: .venv/bin/python examples/ch14-rag-agents/intent_router.py
"""
import re

ID_PATTERNS = {
    "bulletin": re.compile(r"\bSB-\d{3}(?:\s*rev(?:ision)?\s*[A-Z])?\b", re.I),
    "part": re.compile(r"\bA\d{2}-\d{3}\b"),
}
AGG_CUES = re.compile(r"\b(how many|count|per (?:site|month|quarter)|average|total)\b", re.I)

def route(question: str, classifier, threshold: float = 0.7) -> dict:
    """Return a routing decision with the evidence for it, so traces can explain it."""
    ids = {k: p.findall(question) for k, p in ID_PATTERNS.items()}
    if AGG_CUES.search(question):
        return {"route": "aggregate", "reason": "aggregate cue", "ids": ids}
    if ids["bulletin"] and len(question.split()) <= 6:
        return {"route": "lookup", "reason": "bare identifier", "ids": ids}
    label, conf = classifier(question)          # e.g. find / explain / relationship / other
    if conf < threshold:
        return {"route": "clarify_or_plan", "reason": f"low confidence {conf:.2f}", "ids": ids}
    return {"route": label, "reason": f"classifier {conf:.2f}", "ids": ids}


def stub_classifier(question):
    """Deterministic stand-in for an intent classifier: keyword cues -> (label, confidence)."""
    q = question.lower()
    if q.startswith(("why", "what causes", "explain")):
        return "explain", 0.86
    if "supersede" in q or "which units contain" in q:
        return "relationship", 0.81
    if q.startswith(("find", "show", "list")):
        return "find", 0.78
    return "other", 0.41


def main():
    cases = [
        ("How many cold-soak restart incidents per site for A17 since January 2025?", "aggregate"),
        ("Open SB-113 rev C", "lookup"),
        ("Why do A17 units fail in the cold?", "explain"),
        ("Which bulletin supersedes SB-113 rev B for units built after 2024?", "relationship"),
        ("Find incident reports about the A17-004 seal", "find"),
        ("A17 problems", "clarify_or_plan"),
    ]
    for question, expected in cases:
        decision = route(question, stub_classifier)
        print(f"{decision['route']:<16} {decision['reason']:<22} ids={decision['ids']}  <- {question}")
        assert decision["route"] == expected


if __name__ == "__main__":
    main()
