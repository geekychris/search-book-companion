"""Chapter 7, Ranking at Scale and the Feature Lifecycle.
Section: The path of a query through ranking > Learning to rank >
Gradient-boosted rankers in practice.
Source: book/chapters/ch07-ranking-features.adoc, listing at line 318.

Trains LightGBM's lambdarank objective with the book's parameters on a seeded
synthetic learning-to-rank set (400 training and 100 validation queries, 20
candidates each, features bm25, cosine, is_current_approved and age_days, graded
labels 0..4 from a hidden rule), then prints the validation NDCG and the feature
importances. The data are synthetic; the book states no output for this listing.

Needs lightgbm, which is not a companion dependency: the script prints a notice and
exits 0 when it is missing (``uv pip install lightgbm`` to run it).

Run: .venv/bin/python examples/ch07-ranking-features/lambdamart_lightgbm.py
"""
import sys

import numpy as np

try:
    import lightgbm as lgb
except ImportError:  # pragma: no cover - optional dependency
    print("SKIP: lightgbm is not installed (uv pip install lightgbm); nothing to run.")
    sys.exit(0)

FEATURES = ["bm25", "cosine", "is_current_approved", "age_days"]


def make_split(rng, n_queries, per_query=20):
    bm25 = rng.gamma(2.0, 3.0, size=(n_queries, per_query))
    cosine = np.clip(rng.normal(0.65, 0.1, size=(n_queries, per_query)), 0, 1)
    approved = rng.random((n_queries, per_query)) < 0.25
    age = rng.integers(0, 1500, size=(n_queries, per_query))
    utility = 0.15 * bm25 + 6 * (cosine - 0.65) + 1.5 * approved - age / 1000
    utility += rng.normal(0, 0.5, size=utility.shape)
    y = np.digitize(utility, np.quantile(utility, [0.5, 0.75, 0.9, 0.97]))   # 0..4
    X = np.stack([bm25, cosine, approved.astype(float), age.astype(float)], axis=-1)
    return X.reshape(-1, len(FEATURES)), y.reshape(-1), [per_query] * n_queries


def main():
    rng = np.random.default_rng(1729)
    X_train, y_train, group_train = make_split(rng, 400)
    X_valid, y_valid, group_valid = make_split(rng, 100)

    # X: one row per (query, candidate); y: graded labels 0..4; group: candidates per query
    train = lgb.Dataset(X_train, y_train, group=group_train)
    valid = lgb.Dataset(X_valid, y_valid, group=group_valid)

    params = {
        "objective": "lambdarank",
        "metric": "ndcg",
        "ndcg_eval_at": [1, 3, 10],
        "label_gain": [0, 1, 3, 7, 15],        # 2^rel - 1, matching the evaluation chapter
        "learning_rate": 0.05,
        "num_leaves": 31,
        "min_data_in_leaf": 50,
        "feature_pre_filter": False,
    }
    params["verbose"] = -1                     # scaffolding: keep the output short
    params["seed"] = 1729
    model = lgb.train(params, train, num_boost_round=500, valid_sets=[valid],
                      callbacks=[lgb.early_stopping(50, verbose=False)])

    print(f"best iteration: {model.best_iteration}")
    for name, value in model.best_score["valid_0"].items():
        print(f"  validation {name}: {value:.4f}")
    gain = model.feature_importance("gain")
    for f, g in sorted(zip(FEATURES, gain), key=lambda x: -x[1]):
        print(f"  importance (gain) {f:<20} {g:10.1f}")
    assert model.best_score["valid_0"]["ndcg@10"] > 0.5


if __name__ == "__main__":
    main()
