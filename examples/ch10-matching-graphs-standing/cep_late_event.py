"""Complex event processing: "notice, then cold incident within 14 days" with watermarks.

Chapter: Matching, Graphs, and Standing Queries
Section: Search without a search box > From single records to sequences: complex event
processing > Worked example: a timeline with a late event
Source: book/chapters/ch10-matching-graphs-standing.adoc, listing at line 816

Replays the book's five arrivals. With 2 days of allowed lateness, arrival 4 pushes the
watermark to 25, the A17-004 partial match (expires day 24) is dropped, and IR-3007
(event day 21) goes to the late side output. With 7 days the watermark after arrival 4
is 20 and the alert fires on IR-3007. Event IDs match corpus/a17 where they exist;
times are illustrative.

Run: .venv/bin/python examples/ch10-matching-graphs-standing/cep_late_event.py
"""
from collections import defaultdict

WINDOW, LATENESS = 14, 2

class NoticeThenColdIncident:
    def __init__(self):
        self.partial = defaultdict(list)    # part -> [notice_time, ...]
        self.max_time = float("-inf")
        self.late = []

    def watermark(self):
        return self.max_time - LATENESS

    def on_event(self, ev):
        out = []
        if ev["time"] < self.watermark():
            self.late.append(ev)            # side output, not silently dropped
            return out
        self.max_time = max(self.max_time, ev["time"])
        for part in ev.get("parts", []):
            if ev["kind"] == "notice":
                self.partial[part].append(ev["time"])
            elif ev["kind"] == "incident" and ev.get("cold"):
                for t in self.partial[part]:
                    if 0 <= ev["time"] - t <= WINDOW:
                        out.append(("ALERT", part, t, ev["time"]))
        wm = self.watermark()               # expire partial matches the watermark has passed
        for part in list(self.partial):
            self.partial[part] = [t for t in self.partial[part] if t + WINDOW >= wm]
            if not self.partial[part]:
                del self.partial[part]
        return out


EVENTS = [  # arrival order
    {"id": "N1", "time": 10, "kind": "notice", "parts": ["A17-004"]},
    {"id": "IR-3001", "time": 12, "kind": "incident", "parts": ["A17-004"], "cold": False},
    {"id": "IR-3010", "time": 20, "kind": "incident", "parts": ["B22-117"], "cold": True},
    {"id": "unrelated", "time": 27, "kind": "other", "parts": []},
    {"id": "IR-3007", "time": 21, "kind": "incident", "parts": ["A17-004"], "cold": True},
]


def replay(lateness):
    global LATENESS
    LATENESS = lateness
    cep = NoticeThenColdIncident()
    alerts, watermarks = [], []
    print(f"allowed lateness {lateness} days")
    for arrival, ev in enumerate(EVENTS, 1):
        out = cep.on_event(ev)
        alerts += out
        watermarks.append(cep.watermark())
        state = dict(cep.partial)
        print(f"  {arrival}  day {ev['time']:>2}  {ev['id']:<9} watermark {cep.watermark():>4}  "
              f"state {state}  {out or ''}{'  LATE' if ev in cep.late else ''}")
    return alerts, watermarks, cep.late


def main():
    alerts, wms, late = replay(2)
    assert wms == [8, 10, 18, 25, 25]                  # book's "Watermark after" column
    assert alerts == [] and [e["id"] for e in late] == ["IR-3007"]
    alerts, wms, late = replay(7)
    assert wms == [3, 5, 13, 20, 20]                   # dashed ticks in the book's figure
    assert alerts == [("ALERT", "A17-004", 10, 21)] and late == []


if __name__ == "__main__":
    main()
