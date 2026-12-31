"""Chronological BGL alert-annotation classification.

No claim about future incidents, downtime or causal diagnosis.
Model selection and alert-threshold tuning use validation, never held-out test.
"""
from __future__ import annotations

from collections import Counter

import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.feature_extraction.text import HashingVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (average_precision_score, balanced_accuracy_score,
    confusion_matrix, fbeta_score, precision_score, recall_score, roc_auc_score,
    precision_recall_curve)
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder

from .data import LogRecord, SEED

FEATURE_COLUMNS = ["severity", "source", "component", "message"]


def event_frame(records: list[LogRecord]) -> pd.DataFrame:
    """Strict feature-only interface, deliberately no timestamps, IDs or target fields."""
    return pd.DataFrame([(r.event.severity, r.event.source, r.event.component,
                         r.event.message) for r in records], columns=FEATURE_COLUMNS)


def chronological_split(records, population_days=None):
    """70/15/15 by ordered observed calendar day, never split the same day."""
    days = sorted(set(population_days if population_days is not None else
                      (r.day for r in records)))
    if len(days) < 10:
        raise ValueError("need at least 10 observed calendar days for ordered evaluation")
    a, b = int(len(days) * .7), int(len(days) * .85)
    val_start, test_start = days[a], days[b]
    blocks = [[], [], []]
    for record in records:
        blocks[0 if record.day < val_start else 1 if record.day < test_start else 2].append(record)
    for block in blocks:
        if not block or {r.alert for r in block} != {0, 1}:
            raise ValueError("each ordered split needs both annotation classes; increase sample fraction")
    return blocks


class SeverityRate:
    """Strong interpretable score: smoothed label prevalence per severity learned on train."""
    def fit(self, frame, y):
        self.prior_ = float(np.mean(y))
        n, positives = Counter(frame["severity"]), Counter()
        for level, alert in zip(frame["severity"], y):
            positives[level] += int(alert)
        # A fixed pseudo-count prevents extreme probabilities at tiny severities.
        self.rates_ = {level: (positives[level] + 2 * self.prior_) / (count + 2)
                       for level, count in n.items()}
        return self

    def score(self, frame):
        return np.array([self.rates_.get(level, self.prior_) for level in frame["severity"]])


def make_pipeline(include_message: bool):
    parts = [("categorical", OneHotEncoder(handle_unknown="ignore"),
              ["severity", "source", "component"])]
    if include_message:
        # A fixed hashing vocabulary avoids persisting original tokens.
        parts.append(("message", HashingVectorizer(n_features=2**14,
                     alternate_sign=False, ngram_range=(1, 2), norm="l2"), "message"))
    return Pipeline([("features", ColumnTransformer(parts, sparse_threshold=1.0)),
                     ("classifier", LogisticRegression(max_iter=1000, class_weight="balanced",
                                                        random_state=SEED, C=1.0))])


def choose_threshold(y, scores):
    """Maximize validation F2. Tie-break toward precision then higher threshold."""
    p, r, thresholds = precision_recall_curve(y, scores)
    p, r = p[:-1], r[:-1]
    denom = 4 * p + r
    f2 = np.divide(5 * p * r, denom, out=np.zeros_like(denom), where=denom > 0)
    return float(thresholds[max(range(len(thresholds)),
                 key=lambda i: (f2[i], p[i], thresholds[i]))])


def measure(y, scores, threshold):
    pred = scores >= threshold
    tn, fp, fn, tp = confusion_matrix(y, pred, labels=[0, 1]).ravel()
    return {
        "average_precision": float(average_precision_score(y, scores)),
        "roc_auc": float(roc_auc_score(y, scores)),
        "balanced_accuracy": float(balanced_accuracy_score(y, pred)),
        "precision": float(precision_score(y, pred, zero_division=0)),
        "recall": float(recall_score(y, pred, zero_division=0)),
        "f2": float(fbeta_score(y, pred, beta=2, zero_division=0)),
        "threshold": float(threshold), "tn": int(tn), "fp": int(fp),
        "fn": int(fn), "tp": int(tp),
    }


def split_summary(block):
    return {"rows": len(block), "alerts": sum(r.alert for r in block),
            "start_date": min(r.day for r in block).isoformat(),
            "end_date": max(r.day for r in block).isoformat(),
            "observed_days": len({r.day for r in block})}


def run_benchmark(records: list[LogRecord], population_days=None):
    blocks = chronological_split(records, population_days)
    frames = [event_frame(b) for b in blocks]
    labels = [np.array([r.alert for r in b], dtype=np.int8) for b in blocks]
    x_train, x_val, x_test = frames
    y_train, y_val, y_test = labels
    base = SeverityRate().fit(x_train, y_train)
    meta = make_pipeline(False).fit(x_train, y_train)
    message = make_pipeline(True).fit(x_train, y_train)
    models = {
        "Severity-rate baseline": base.score,
        "Metadata logistic": lambda x: meta.predict_proba(x)[:, 1],
        "Message + metadata logistic": lambda x: message.predict_proba(x)[:, 1],
    }
    validation, thresholds = {}, {}
    for name, score in models.items():
        values = score(x_val)
        thresholds[name] = choose_threshold(y_val, values)
        validation[name] = measure(y_val, values, thresholds[name])

    # Tie-break toward simpler model when AP equal; dict insertion order encodes priority.
    selection = max(validation, key=lambda name: validation[name]["average_precision"])
    test = {name: measure(y_test, score(x_test), thresholds[name])
            for name, score in models.items()}
    # The majority prior provides context, not the primary comparison.
    prior = np.full(len(y_test), np.mean(y_train))
    test["Prior-only context"] = measure(y_test, prior, 0.5)

    # Estimate generalization to entirely unseen normalized messages.
    # This reports aggregate counts only; original or normalized text is never published.
    train_patterns = set(x_train["message"])
    novelty = np.array([v not in train_patterns for v in x_test["message"]])
    chosen_scores = models[selection](x_test)
    subgroup = {}
    for name, mask in (("seen_normalized_text", ~novelty), ("unseen_normalized_text", novelty)):
        sub_y, sub_scores = y_test[mask], chosen_scores[mask]
        subgroup[name] = {"rows": int(mask.sum()), "alerts": int(sub_y.sum()),
                          "metrics": measure(sub_y, sub_scores, thresholds[selection])
                          if len(set(sub_y)) == 2 else None}
    return {
        "selected_model": selection,
        "model_selection": "max validation average precision; simpler model wins ties",
        "threshold_selection": "max validation F2; prefer precision then high threshold on ties",
        "splits": dict(zip(("train", "validation", "test"), map(split_summary, blocks))),
        "validation": validation, "test": test, "test_text_novelty": subgroup,
        "score_is_uncalibrated": True,
        "target": "non-dash LogHub alert tag on same event; not future incident/outage",
        "feature_contract": FEATURE_COLUMNS,
    }
