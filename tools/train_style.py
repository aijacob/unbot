#!/usr/bin/env python3
"""Fit the style model in skills/unbot/scripts/unbot.py and print how well it does on held-out texts.

    pip install pandas pyarrow scikit-learn numpy
    python tools/train_style.py DATA_DIR            # prints the numbers
    python tools/train_style.py DATA_DIR --write    # and updates unbot.py

DATA_DIR holds these files from Hugging Face:

- browndw/human-ai-parallel-corpus (MIT), text_data/:
  hape-text_human-chunk-2.parquet, hape-text_gpt-4o-2024-08-06.parquet, hape-text_llama-3-70B-Instruct.parquet
- wasitaigeneratedcom/ai-detector-benchmark-2026-09 (licence per row), data/benchmark.parquet

Rows under a non-commercial licence are used for testing only. No text from either set is stored in this repository.
"""
import hashlib
import importlib.util
import os
import re
import sys

import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPT = os.path.join(HERE, "..", "skills", "unbot", "scripts", "unbot.py")
spec = importlib.util.spec_from_file_location("unbot", SCRIPT)
unbot = importlib.util.module_from_spec(spec)
sys.modules["unbot"] = unbot
spec.loader.exec_module(unbot)


def bucket(s):
    return int(hashlib.md5(s.encode()).hexdigest(), 16)


def features(text, limit=None):
    if limit:
        text = " ".join(text.strip().split(" ")[:limit])
    paras = unbot._style_paragraphs(unbot.Doc("x.txt", text))
    return unbot.style_features(paras) if paras else None


def load(data):
    rows = []
    for name, ai in (("human-chunk-2", 0), ("gpt-4o-2024-08-06", 1), ("llama-3-70B-Instruct", 1)):
        df = pd.read_parquet(os.path.join(data, "hape-text_%s.parquet" % name))
        for doc_id, text in zip(df.doc_id, df.text):
            key = doc_id.split("@")[0]
            genre = key.split("_")[0]
            if genre not in ("blog", "fic", "news", "acad") or bucket(key) % 4:
                continue
            words = text.strip().split(" ")
            if len(words) < 150:
                continue
            size = [150, 250, 400, 600][bucket(key) // 4 % 4]  # so the model isn't tied to one length
            f = features(" ".join(words[:size]))
            if f:
                rows.append((f, ai, "matched", genre, bucket(key + "s") % 3 != 0, " ".join(words), min(size, len(words))))
    df = pd.read_parquet(os.path.join(data, "benchmark.parquet"))
    df = df[(df.lang == "en") & df.text_available & df.text.notna()]
    old = {"gemini-2.0-flash", "gemini-2.5-flash", "gpt-4.1", "gpt-4.1-mini", "claude-opus-4", "claude-sonnet-4",
           "llama-4-maverick", "llama-3.1-8b-instant", "qwen3-32b"}
    for r in df.itertuples():
        human = r.label == "human"
        if not human and (r.group != "ai_raw" or r.generator in old) or r.words < unbot.STYLE_MIN_WORDS:
            continue
        f = features(r.text)
        if f:
            train = bucket(r.id) % 2 == 0 and "NC" not in str(r.text_license)
            rows.append((f, int(not human), "2026", r.group.split("/")[-1], train, r.text, r.words))
    return rows


def main():
    rows = load(sys.argv[1])
    keys = list(rows[0][0])
    X = np.sqrt(np.maximum([[r[0][k] for k in keys] for r in rows], 0))
    y, src, grp, tr = (np.array([r[i] for r in rows]) for i in (1, 2, 3, 4))
    mu, sd = X[tr].mean(0), X[tr].std(0) + 1e-6
    Z = np.clip((X - mu) / sd, -3, 3)
    w = np.zeros(len(y))
    for s, k in (("matched", 1.0), ("2026", 1.5)):
        for label in (0, 1):
            m = tr & (src == s) & (y == label)
            w[m] = k * 1000 / m.sum()
            print("train %-8s %-6s %5d   test %5d" % (s, ("people", "AI")[label], m.sum(), (~tr & (src == s) & (y == label)).sum()))
    model = LogisticRegression(C=0.01, max_iter=5000).fit(Z[tr], y[tr], sample_weight=w[tr])
    te = ~tr
    people = te & (y == 0)
    qs = [1, 5, 10, 20, 30, 40, 50, 60, 70, 80, 85, 90, 95, 97, 99]

    def score(fs):
        m = np.sqrt(np.maximum([[f[k] for k in keys] for f in fs], 0))
        return model.decision_function(np.clip((m - mu) / sd, -3, 3))

    # One curve per length: cut every held-out text by a person to that length and take percentiles.
    curves = {}
    texts = [r[5] for r, m in zip(rows, people) if m]
    for size in (100, 150, 250, 450):
        long_enough = [t for t in texts if len(t.split()) >= size * 0.95]
        raw = score([features(t, size) for t in long_enough])
        curves[size] = tuple((q, round(float(np.quantile(raw, q / 100)), 3)) for q in qs)
        print("curve for %d words: %d texts, 95th percentile %.2f" % (size, len(raw), dict(curves[size])[95]))
    unbot.STYLE_PEOPLE = curves
    p = score([r[0] for r in rows])
    pct = np.array([unbot._style_percentile(v, r[6]) for v, r in zip(p, rows)])
    hit = pct >= unbot.STYLE_ASSISTANT
    for s in ("2026", "matched"):
        m = te & (src == s)
        print("held out, %-8s AUC %.3f, reads like an assistant: %.0f%% of AI, %.0f%% of people"
              % (s, roc_auc_score(y[m], p[m]), 100 * hit[m & (y == 1)].mean(), 100 * hit[m & (y == 0)].mean()))
    for g in sorted(set(grp[people])):
        m = people & (grp == g)
        print("    people, %-12s n=%4d flagged %.0f%%" % (g, m.sum(), 100 * hit[m].mean()))
    coef = dict(zip(keys, model.coef_[0]))
    for k, v in sorted(coef.items(), key=lambda x: x[1]):
        print("  %-18s %+.2f" % (k, v))
    if "--write" in sys.argv:
        text = open(SCRIPT, encoding="utf-8").read()
        body = "STYLE_MODEL = {\n" + "".join('    "%s": (%.3f, %.3f, %.3f),\n' % (k, a, b, coef[k]) for k, a, b in zip(keys, mu, sd)) + "}\n"
        text = re.sub(r"STYLE_MODEL = \{.*?\}\n", lambda _: body, text, count=1, flags=re.S)
        text = re.sub(r"STYLE_BIAS = [-\d.]+", "STYLE_BIAS = %.3f" % model.intercept_[0], text, count=1)
        table = "STYLE_PEOPLE = {\n" + "".join(
            "    %d: (%s),\n" % (k, ", ".join("(%d, %.3f)" % q for q in v)) for k, v in curves.items()) + "}\n"
        text = re.sub(r"STYLE_PEOPLE = \{.*?\}\n", lambda _: table, text, count=1, flags=re.S)
        open(SCRIPT, "w", encoding="utf-8").write(text)
        print("wrote", os.path.relpath(SCRIPT))


if __name__ == "__main__":
    main()
