"""Check every backend's scores against XGBoost and summarise the benchmark.

Usage: python compare.py DATA_DIR RESULTS_DIR MODEL K [--ref BACKEND] [RESULT_LOG ...]

--ref BACKEND compares against that backend's output instead of XGBoost. It is
used for the upstream's committed scorers, which ship without the model file.

For each <backend>_<MODEL>_scores.f32 in RESULTS_DIR: max and mean absolute
difference from XGBoost per user (users 4-6 have missing user features), and
whether the backend's top-K for user 0 is a valid top-K of XGBoost's scores
(same set, or differences only among items tied at the K-th score within
tolerance). Then prints a throughput table from the RESULT lines in the logs.
Exit status 1 if any backend fails the tolerance.
"""
import glob
import os
import re
import sys

import numpy as np

TOL = 1e-5
USER_LABELS = ["user 0", "user 1", "user 2", "user 3",
               "user 4 (1 NaN feature)", "user 5 (2 NaN)", "user 6 (all NaN)"]


def main():
    data, res, model, k = sys.argv[1], sys.argv[2], sys.argv[3], int(sys.argv[4])
    rest = sys.argv[5:]
    ref = None
    if rest[:1] == ["--ref"]:
        ref, rest = rest[1], rest[2:]
    logs = rest
    n_items, n_users, v, uf, itf = map(int, open(os.path.join(data, "meta.txt")).read().split())
    ok = True
    if ref is None:
        exp = np.fromfile(os.path.join(data, "expected.f32"), np.float32).reshape(n_users, v)
        ref_label = "XGBoost"
    else:
        rp = os.path.join(res, f"{ref}_{model}_scores.f32")
        if not os.path.exists(rp):
            print(f"\n(no {ref} output for the {model} model; skipping its correctness check)")
            exp = None
        else:
            exp = np.fromfile(rp, np.float32).reshape(n_users, v).astype(np.float64)
        ref_label = f"the {ref} scorer (no model file to run XGBoost on)"

    paths = sorted(glob.glob(os.path.join(res, f"*_{model}_scores.f32"))) if exp is not None else []
    if exp is not None:
        print(f"\n--- Correctness vs {ref_label} ({model} model, {v:,} items x {n_users} users, tolerance {TOL:g}) ---")
    for path in paths:
        backend = os.path.basename(path).split(f"_{model}_")[0]
        if backend == ref:
            continue
        got = np.fromfile(path, np.float32).reshape(n_users, v)
        d = np.abs(got.astype(np.float64) - exp)
        worst = d.max()
        status = "PASS" if worst < TOL else "FAIL"
        ok &= worst < TOL
        per_user = ", ".join(f"{d[u].max():.1e}" for u in range(n_users))
        print(f"  {backend:<6} {status}  max |diff| {worst:.2e}  mean {d.mean():.2e}  per user: {per_user}")

        tk_path = path.replace("_scores.f32", "_topk.i32")
        if os.path.exists(tk_path):
            idx = np.fromfile(tk_path, np.int32)
            e0 = exp[0]
            kth = np.sort(e0)[-k]
            valid = (idx >= 0).all() and len(set(idx.tolist())) == k and (e0[idx] >= kth - TOL).all()
            exact = len(set(idx.tolist()) & set(np.argsort(-e0, kind="stable")[:k].tolist()))
            ties = int((np.abs(e0 - kth) <= TOL).sum())
            ok &= bool(valid)
            print(f"         top-{k} of user 0: {'valid' if valid else 'INVALID'}"
                  f" ({exact}/{k} identical indices; {ties} items tie at the K-th score {kth:.6f})")
    if exp is not None and not [p for p in paths if not os.path.basename(p).startswith(f"{ref}_")]:
        print("  (no other backend outputs to compare)")

    rows = []
    pat = re.compile(r"RESULT backend=(\S+) model=(\S+) op=(\S+) n=(\d+) k=(\d+) ms=([\d.]+) mitems_s=([\d.]+)")
    for log in logs:
        if os.path.exists(log):
            for line in open(log):
                m = pat.search(line)
                if m and m.group(2) == model:
                    rows.append(m.groups())
    if rows:
        print(f"\n--- Throughput ({model} model; user 0 against the first N resident items) ---")
        print(f"  {'backend':<15} {'operation':<22} {'N':>10} {'ms':>10} {'M items/s':>11}")
        for b, _, op, n, kk, ms, mi in rows:
            opk = f"{op} (K={kk})" if int(kk) else op
            print(f"  {b:<15} {opk:<22} {int(n):>10,} {float(ms):>10.2f} {float(mi):>11.1f}")
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
