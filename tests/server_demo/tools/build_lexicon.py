"""Rebuild app/scoring/lexicon_fr.tsv and lexicon_fr_quantiles.json from the hackathon data.

    pip install pandas scipy scikit-learn
    python tools/build_lexicon.py ../../data          # folder with x_train_final.csv, x_test_final.csv

Why a learned lexicon: data/ has no word list. For each speech it gives aggregates of the
NRC VAD lexicon (nrc_V_median, nrc_A_median, ...), computed upstream on an English
translation, so the French word -> value mapping can't be read back exactly. We learn it:
each speech's median is modelled as the average of its (content) words' values, fitted by
ridge regression (one fit on the ~700k speeches of <= 300 characters, one on all ~1.2M speeches
of <= 2500 characters for extra vocabulary). The post score is the median of its words' values.
The shipped lexicon (71k words) was built this way; held-out check on 20,000 short speeches:
correlation 0.67 (valence) and 0.58 (arousal) with the dataset's nrc_V_median / nrc_A_median.

Prints the held-out check: correlation between the median of the learned word values and the
dataset's nrc_V_median / nrc_A_median on 20,000 speeches not used for fitting.
"""
import json
import random
import re
import sys
from collections import Counter
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.sparse import csr_matrix
from sklearn.linear_model import Ridge

OUT = Path(__file__).resolve().parent.parent / "app" / "scoring"
TOKEN = re.compile(r"[a-zà-öø-ÿœæ]+")
MAX_CHARS = 2500        # long speeches carry little word-level signal and cost memory
MIN_DOCS = 8            # keep words seen in at least this many speeches
# French function words: never scored (they carry no tone and would pull every median to neutral).
STOP = set("""a à ai aie ait as au aux avec avez avons avait c ça ce ceci cela celle celles celui ces cet cette chaque
ci comme d dans de des du elle elles en es est et étaient était été être eu eux il ils j je l la le les leur leurs lui
m ma mais me même mes moi mon n ne ni nos notre nous on ont ou où par pas pour qu que quel quelle quels qui s sa sans se
ses si son sont soit sur t ta te tes toi ton tu un une vos votre vous y aussi alors donc car cependant ici là très
plus moins bien tout tous toute toutes fait faire font dit dire peut peuvent doit sera serait avoir sommes êtes
monsieur madame mesdames messieurs président ministre collègues cher chers chère""".split())


def tokens(text):
    return [w for w in TOKEN.findall(text.lower()) if w not in STOP and len(w) > 1]


def load(data_dir):
    texts, ys = [], []
    for f in ("x_train_final.csv", "x_test_final.csv"):
        for ch in pd.read_csv(Path(data_dir) / f, usecols=["clean_text", "nrc_V_median", "nrc_A_median"], chunksize=100_000):
            ch = ch.dropna()
            ch = ch[ch.clean_text.str.len() <= MAX_CHARS]
            texts += ch.clean_text.tolist()
            ys += ch[["nrc_V_median", "nrc_A_median"]].values.tolist()
    return texts, np.array(ys)


def fit(texts, ys, seed=0):
    docs = [tokens(t) for t in texts]
    idx = list(range(len(docs)))
    random.Random(seed).shuffle(idx)
    test, train = idx[:20000], idx[20000:]
    df = Counter(w for i in train for w in set(docs[i]))
    vocab = {w: j for j, w in enumerate(w for w, c in df.items() if c >= MIN_DOCS)}

    def matrix(ids):
        data, ri, ci = [], [], []
        for r, i in enumerate(ids):
            ws = [w for w in docs[i] if w in vocab]
            for w, c in Counter(ws).items():
                data.append(c / len(ws)); ri.append(r); ci.append(vocab[w])
        return csr_matrix((data, (ri, ci)), shape=(len(ids), len(vocab)))

    keep = [i for i in train if any(w in vocab for w in docs[i])]
    model = Ridge(alpha=1.0, fit_intercept=False).fit(matrix(keep), ys[keep])
    vals = np.clip(model.coef_.T, 0, 1)
    lex = {w: (float(vals[j, 0]), float(vals[j, 1])) for w, j in vocab.items()}

    def median_scores(ids):
        out, tgt = [], []
        for i in ids:
            v = [lex[w] for w in docs[i] if w in lex]
            if v:
                out.append(np.median(np.array(v), axis=0)); tgt.append(ys[i])
        return np.array(out), np.array(tgt)

    p, t = median_scores(test)
    report = {n: {"corr": round(float(np.corrcoef(p[:, k], t[:, k])[0, 1]), 3),
                  "mae": round(float(np.abs(p[:, k] - t[:, k]).mean()), 4),
                  "mae_constant_baseline": round(float(np.abs(t[:, k] - np.median(ys[train][:, k])).mean()), 4)}
              for k, n in ((0, "valence"), (1, "arousal"))}
    report["held_out_speeches"] = len(p)
    report["vocabulary"] = len(lex)
    # percentiles of the model's own output on the corpus, for CalibratedWordMedianScorer
    sample, _ = median_scores(train[:60000])
    q = np.linspace(0, 100, 101)
    quantiles = {"source": "word-median scores of 60,000 speeches from data/",
                 "valence": np.percentile(sample[:, 0], q).round(4).tolist(),
                 "arousal": np.percentile(sample[:, 1], q).round(4).tolist(),
                 "held_out_check": report}
    return lex, quantiles


def main():
    data_dir = sys.argv[1] if len(sys.argv) > 1 else "../../data"
    texts, ys = load(data_dir)
    print(f"{len(texts)} speeches loaded")
    # Posts are short, so short speeches give the most faithful word values. Long speeches
    # add vocabulary: words only seen there take their values from the second fit.
    short = [i for i, t in enumerate(texts) if len(t) <= 300]
    lex_short, quantiles = fit([texts[i] for i in short], ys[short])
    lex_all, _ = fit(texts, ys)
    lex = {**lex_all, **lex_short}
    with open(OUT / "lexicon_fr.tsv", "w", encoding="utf-8") as f:
        f.write("word\tvalence\tarousal\n")
        for w in sorted(lex):
            f.write(f"{w}\t{lex[w][0]:.4f}\t{lex[w][1]:.4f}\n")
    (OUT / "lexicon_fr_quantiles.json").write_text(json.dumps(quantiles, ensure_ascii=False))
    print(json.dumps(quantiles["held_out_check"], indent=2))


if __name__ == "__main__":
    main()
