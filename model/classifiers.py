"""The candidate classifiers for DeteCam G1, in the order of SPEC-001 section 4. All of them work on the features of
traffic_features.py. For training and evaluation only: the receiver uses camera_judge.py.

  1. Simple rule baseline
  2. Logistic regression (linear)
  3. Shallow gradient-boosted trees
  4. Small 1-hidden-layer neural network (MLP)
"""
import numpy as np
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.neural_network import MLPClassifier
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

from traffic_features import rule_score


class RuleBaselineClassifier:
    """Simple transparent traffic-physics rule baseline (no ML training; threshold tuned only on train fold)."""
    def __init__(self):
        self.best_thr = 0.5

    def fit(self, X, y):
        scores = rule_score(X)
        best_j = -1.0
        for thr in np.linspace(0.25, 0.85, 61):
            pred = scores >= thr
            tp = np.sum(pred & (y == 1))
            fn = np.sum((~pred) & (y == 1))
            fp = np.sum(pred & (y == 0))
            tn = np.sum((~pred) & (y == 0))
            rec = tp / max(tp + fn, 1)
            fpr = fp / max(fp + tn, 1)
            j = rec - 1.5 * fpr  # prioritize low FPR alongside high recall
            if j > best_j:
                best_j = j
                self.best_thr = float(thr)
        return self

    def predict_proba(self, X):
        p = np.clip(rule_score(X), 0.0, 1.0)
        return np.stack([1.0 - p, p], axis=1)

    def predict(self, X):
        return (rule_score(X) >= self.best_thr).astype(int)


def make_candidate_models(seed=42):
    """Return ordered candidate models per SPEC-001 section 4 (Rule -> Logistic -> GBDT -> Small MLP)."""
    return {
        "Rule-Baseline": RuleBaselineClassifier(),
        "LogisticRegression": Pipeline([
            ("sc", StandardScaler()),
            ("clf", LogisticRegression(C=0.3, class_weight="balanced", max_iter=1000, random_state=seed)),
        ]),
        "HistGBDT-Shallow": HistGradientBoostingClassifier(
            max_depth=3, max_iter=80, learning_rate=0.06, min_samples_leaf=20,
            l2_regularization=2.0, class_weight="balanced", random_state=seed,
        ),
        "SmallMLP": Pipeline([
            ("sc", StandardScaler()),
            ("clf", MLPClassifier(
                hidden_layer_sizes=(32,), alpha=0.5, max_iter=300,
                early_stopping=True, random_state=seed,
            )),
        ]),
    }
