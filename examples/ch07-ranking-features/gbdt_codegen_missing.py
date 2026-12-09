"""Chapter 7, Ranking at Scale and the Feature Lifecycle.
Section: The path of a query through ranking > Tree ensembles on modern hardware >
Case study: the GBDT accelerated ranker framework.
Source: book/chapters/ch07-ranking-features.adoc, listing at line 492.

The book's listing is an abridged excerpt of the framework's ``_emit_node`` (from
python/cuda_codegen/generator.py). The scaffolding wraps the excerpt, unchanged
(``...`` is a no-op Python statement), in a function so it can run, prints the C
condition it emits for a node whose missing-value branch goes to "yes" and for one
whose missing-value branch goes to "no", and checks the IEEE 754 point the book makes:
every comparison with NaN is false, so ``!(f >= t)`` sends NaN to "yes" and
``f < t`` sends it to "else". Thresholds are illustrative.

Run: .venv/bin/python examples/ch07-ranking-features/gbdt_codegen_missing.py
"""
import math


def emit_condition(lines, pad, feat_idx, threshold, missing_id, yes_id, no_id):
    # From gbdt_accelerated_ranker_framework: python/cuda_codegen/generator.py (_emit_node, abridged)
    if missing_id == yes_id:
        # NaN routes same as "yes" (f < threshold).
        # !(f >= threshold) is true for both (f < threshold) AND NaN.
        lines.append(f"{pad}if (!(f[{feat_idx}] >= {threshold:.8f}f)) {{ ")
        ...
    elif missing_id == no_id:
        # (f < threshold) is false for NaN, so NaN falls into else.
        lines.append(f"{pad}if (f[{feat_idx}] < {threshold:.8f}f) {{ ")


def main():
    lines = []
    emit_condition(lines, "    ", 3, 0.5, missing_id=1, yes_id=1, no_id=2)
    emit_condition(lines, "    ", 7, 12.25, missing_id=2, yes_id=1, no_id=2)
    print("\n".join(lines))
    assert lines[0] == "    if (!(f[3] >= 0.50000000f)) { "
    assert lines[1] == "    if (f[7] < 12.25000000f) { "

    t = 0.5
    for f in [0.2, 0.9, math.nan]:
        yes_branch = not (f >= t)       # missing -> yes
        no_branch_cond = f < t          # missing -> no (else)
        print(f"f = {f!s:>4}: !(f >= t) -> {'yes' if yes_branch else 'no'};   "
              f"f < t -> {'yes' if no_branch_cond else 'no (else)'}")
    assert not (math.nan >= t) and not (math.nan < t)


if __name__ == "__main__":
    main()
