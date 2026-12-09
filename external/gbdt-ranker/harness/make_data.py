"""Make the shared test data for the cross-backend harness.

Writes into OUT_DIR:
  items.f32     n_items x NUM_ITEM_FEATURES float32, row-major (the resident catalogue)
  users.f32     n_users x NUM_USER_FEATURES float32 (one request each)
  expected.f32  n_users x verify_n float32: XGBoost's predictions for the first
                verify_n items, the reference every backend is checked against
  meta.txt      "n_items n_users verify_n n_user_features n_item_features"

Feature values are bootstrapped from the example's own synthetic merchant data
(examples/train/dataset.py), so trees take realistic paths. A fraction of item
values is set to NaN, and the user set deliberately includes users with missing
features, which upstream verify.py never exercises (ch07 notes this).

Usage: python make_data.py MODEL.ubj TRAIN_DIR OUT_DIR [--n-items N] [--verify-n V]
"""
import argparse
import os
import sys

import numpy as np
import xgboost as xgb


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("model")
    ap.add_argument("train_dir", help="upstream examples/train (for dataset.py)")
    ap.add_argument("out_dir")
    ap.add_argument("--n-items", type=int, default=5_000_000)
    ap.add_argument("--verify-n", type=int, default=200_000)
    ap.add_argument("--user-features", type=int, default=5)
    ap.add_argument("--nan-fraction", type=float, default=0.02)
    ap.add_argument("--seed", type=int, default=2026)
    a = ap.parse_args()

    sys.path.insert(0, os.path.abspath(a.train_dir))
    from dataset import FEATURE_NAMES, generate_dataset  # noqa: E402

    rng = np.random.default_rng(a.seed)
    base = generate_dataset(100_000, seed=a.seed)[FEATURE_NAMES].to_numpy(np.float32)
    uf = a.user_features
    nf = base.shape[1]

    # Catalogue: item columns of randomly chosen rows.
    items = base[rng.integers(0, len(base), a.n_items), uf:].copy()
    mask = rng.random(items.shape) < a.nan_fraction
    items[mask] = np.nan

    # Requests: four ordinary users, then three with missing user features.
    users = base[rng.integers(0, len(base), 7), :uf].copy()
    users[4, 0] = np.nan            # one missing user feature
    users[5, [1, 3]] = np.nan       # two missing
    users[6, :] = np.nan            # all user features missing (vs the proto's zero vector)

    v = min(a.verify_n, a.n_items)
    booster = xgb.Booster()
    booster.load_model(a.model)
    expected = np.empty((len(users), v), np.float32)
    for u in range(len(users)):
        X = np.empty((v, nf), np.float32)
        X[:, :uf] = users[u]
        X[:, uf:] = items[:v]
        expected[u] = booster.inplace_predict(X, missing=np.nan)

    os.makedirs(a.out_dir, exist_ok=True)
    items.tofile(os.path.join(a.out_dir, "items.f32"))
    users.tofile(os.path.join(a.out_dir, "users.f32"))
    expected.tofile(os.path.join(a.out_dir, "expected.f32"))
    with open(os.path.join(a.out_dir, "meta.txt"), "w") as f:
        f.write(f"{a.n_items} {len(users)} {v} {uf} {nf - uf}\n")
    print(f"data: {a.n_items:,} items ({items.nbytes / 2**20:.0f} MB), {len(users)} users, "
          f"XGBoost reference for the first {v:,} items, {mask.mean():.1%} item values NaN")


if __name__ == "__main__":
    main()
