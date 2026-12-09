"""Off-policy evaluation: IPS, clipping, SNIPS, effective sample size, doubly robust.

Chapter: Feedback, Exposure, and Optimization
Section: Four tracks of evidence > Counterfactual evaluation and learning > Worked example:
IPS, clipping, SNIPS, effective sample size, doubly robust
Source: book/chapters/ch17-feedback.adoc, listing at line 450

Runs the book's ten logged impressions (actions B = SB-113 rev B, C = rev C, S = SB-097).
Book values: ips 1.825, snips 0.967, ess 2.2, dm 0.575, dr 1.289; with clip=3, ips 0.625
and dr 0.809; with clip=5, ips 1.025. Logs and rewards are illustrative.

Run: .venv/bin/python examples/ch17-feedback/off_policy_estimates.py
"""
import numpy as np

def ope_estimates(actions, propensities, rewards, target_probs, reward_model, clip=None):
    """Off-policy estimates for a single-slot policy.
    actions: logged action ids; propensities: logging probs of those actions;
    rewards: observed rewards; target_probs: dict action -> pi(a);
    reward_model: dict action -> r_hat(a)."""
    p = np.asarray(propensities, float)
    r = np.asarray(rewards, float)
    w = np.array([target_probs[a] for a in actions]) / p
    if clip is not None:
        w = np.minimum(w, clip)
    n = len(r)
    ips = (w * r).sum() / n
    snips = (w * r).sum() / w.sum()
    ess = w.sum() ** 2 / (w ** 2).sum()
    dm = sum(target_probs[a] * reward_model[a] for a in target_probs)
    rhat_logged = np.array([reward_model[a] for a in actions])
    dr = dm + (w * (r - rhat_logged)).sum() / n
    return dict(ips=ips, snips=snips, ess=ess, dm=dm, dr=dr)

acts = list("BBBCBSBCBB")
props = [0.8, 0.8, 0.8, 0.1, 0.8, 0.1, 0.8, 0.1, 0.8, 0.8]
rews = [0, 1, 0, 1, 0, 0, 1, 1, 0, 0]
pi = {"B": 0.1, "C": 0.9, "S": 0.0}
rhat = {"B": 0.35, "C": 0.60, "S": 0.20}


def main():
    full = ope_estimates(acts, props, rews, pi, rhat)
    print(full)          # ips 1.825, snips 0.967, ess 2.2, dr 1.289
    clipped = ope_estimates(acts, props, rews, pi, rhat, clip=3)
    print(clipped)  # ips 0.625, dr 0.809
    clip5 = ope_estimates(acts, props, rews, pi, rhat, clip=5)
    print(f"clip=5: ips {clip5['ips']:.3f}")
    assert round(full["ips"], 3) == 1.825 and round(full["snips"], 3) == 0.967
    assert round(full["ess"], 1) == 2.2 and round(full["dm"], 3) == 0.575
    assert abs(full["dr"] - 1.289) < 0.0005          # exact: 1.28938
    assert round(clipped["ips"], 3) == 0.625 and abs(clipped["dr"] - 0.809) < 0.0005
    assert round(clip5["ips"], 3) == 1.025


if __name__ == "__main__":
    main()
