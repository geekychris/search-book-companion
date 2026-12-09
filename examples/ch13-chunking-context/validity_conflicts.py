"""Validity checks on evidence: superseded, out of scope, contradictory, missing.

Chapter: Chunking and Reconstructing Context
Section: Four units that can differ > Conflicting evidence and validity checks
Source: book/chapters/ch13-chunking-context.adoc, listing at line 583

Builds evidence units from corpus/a17 (SB-113 rev B and rev C, and the disputed incident
reports IR-2305 "seal leakage" and IR-2310 "relay icing") plus two illustrative approved
bulletins that prescribe different torque values for the same part (the corpus has no
such pair). ``applies``, ``group_by_slot`` and the ``Unit`` class are scaffolding the
listing assumes. Prints each unit's status and authority, the contradictory slots and
the missing slots, for a unit built 2025-06-01, as of 2026-12-01.

Run: .venv/bin/python examples/ch13-chunking-context/validity_conflicts.py
"""
import json
from collections import defaultdict
from dataclasses import dataclass, field
from pathlib import Path

CORPUS = Path(__file__).resolve().parents[2] / "corpus/a17/records.ndjson"

AUTHORITY = {"approved": 3, "released": 2, "draft": 1, "incident_report": 1, "unknown": 0}

def annotate(units, as_of, scope):
    """Attach a status to each evidence unit; detect conflicts per claim slot."""
    for u in units:
        if u.valid_to and u.valid_to <= as_of:
            u.status = "superseded"
        elif not applies(u.applicability, scope):
            u.status = "out_of_scope"
        else:
            u.status = "valid"
        u.authority = AUTHORITY.get(u.revision_status, 0)

    conflicts = []
    for slot, group in group_by_slot(units).items():    # e.g. ("A17-004", "torque")
        valid = [u for u in group if u.status == "valid" and u.authority >= 3]
        values = {u.slot_value(slot) for u in valid}
        if len(values) > 1:
            conflicts.append((slot, valid))                # contradictory authorities
    return units, conflicts

def missing_slots(required_slots, units):
    covered = {slot for u in units if u.status == "valid" for slot in u.slots}
    return [s for s in required_slots if s not in covered]


# ----------------------------------------------------------------- scaffolding
@dataclass
class Unit:
    id: str
    revision_status: str
    valid_to: str | None
    applicability: dict | None
    claims: dict = field(default_factory=dict)       # slot -> value
    status: str = ""
    authority: int = 0

    @property
    def slots(self):
        return list(self.claims)

    def slot_value(self, slot):
        return self.claims[slot]


def applies(applicability, scope):
    if not applicability:
        return True
    built = scope["built"]
    if "built_before" in applicability and not built < applicability["built_before"]:
        return False
    if "built_from" in applicability and not built >= applicability["built_from"]:
        return False
    return True


def group_by_slot(units):
    groups = defaultdict(list)
    for u in units:
        for slot in u.slots:
            groups[slot].append(u)
    return groups


def main():
    recs = {r["revision_id"]: r for r in map(json.loads, CORPUS.open(encoding="utf-8"))}
    status = lambda r: "incident_report" if r["type"] == "incident_report" else r["status"]
    b, c = recs["SB-113@B"], recs["SB-113@C"]
    units = [
        Unit("SB-113@B", status(b), b["valid_to"], {"built_before": "2024-03-01"},
             {("A17-004", "fix"): "replace seal with low-temperature elastomer"}),
        Unit("SB-113@C", status(c), c["valid_to"], {"built_from": "2024-03-01"},
             {("A17-004", "fix"): "pre-warm cycle and start inhibit"}),
        Unit("IR-2305@1", status(recs["IR-2305@1"]), None, None,
             {("A17", "cold failure cause"): "seal leakage"}),
        Unit("IR-2310@1", status(recs["IR-2310@1"]), None, None,
             {("A17", "cold failure cause"): "relay icing"}),
        # Illustrative: two current approved bulletins disagreeing on a torque value.
        Unit("SB-901@A (illustrative)", "approved", None, None, {("A17-022", "torque"): "4.5 N m"}),
        Unit("SB-902@A (illustrative)", "approved", None, None, {("A17-022", "torque"): "5.0 N m"}),
    ]
    units, conflicts = annotate(units, as_of="2026-12-01", scope={"built": "2025-06-01"})
    for u in units:
        print(f"{u.id:<26} status={u.status:<12} authority={u.authority}")
    print("contradictory:", [(slot, [u.id for u in g]) for slot, g in conflicts])
    required = [("A17-004", "fix"), ("A17", "cold failure cause"), ("A17-009", "fix")]
    missing = missing_slots(required, units)
    print("missing:", missing)

    by_id = {u.id: u for u in units}
    assert by_id["SB-113@B"].status == "superseded" and by_id["SB-113@C"].status == "valid"
    # Disputed incident reports are evidence (authority 1), not contradictory authorities.
    assert [slot for slot, _ in conflicts] == [("A17-022", "torque")]
    assert missing == [("A17-009", "fix")]


if __name__ == "__main__":
    main()
