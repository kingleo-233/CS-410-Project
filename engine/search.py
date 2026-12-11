"""BM25 ranking over item text, used for the optional free-text part of a query."""
import math
import re
from collections import Counter

STOPWORDS = set("a an and the for of to in on with my i me want need some good great very also "
                "is it that this be can will would like mostly mainly lot lots bit".split())


def tokenize(text):
    return [t for t in re.findall(r"[a-z0-9]+(?:\.[0-9]+)?", text.lower()) if t not in STOPWORDS]


class BM25:
    def __init__(self, docs, k1=1.5, b=0.75):
        """docs: list of strings."""
        self.k1, self.b = k1, b
        self.tfs = [Counter(tokenize(d)) for d in docs]
        self.lens = [sum(tf.values()) for tf in self.tfs]
        self.avg_len = sum(self.lens) / max(1, len(self.lens))
        df = Counter(t for tf in self.tfs for t in tf)
        n = len(docs)
        self.idf = {t: math.log(1 + (n - f + 0.5) / (f + 0.5)) for t, f in df.items()}

    def scores(self, query_terms):
        out = []
        for tf, ln in zip(self.tfs, self.lens):
            s = 0.0
            for t in query_terms:
                if t in tf:
                    f = tf[t]
                    s += self.idf[t] * f * (self.k1 + 1) / (f + self.k1 * (1 - self.b + self.b * ln / self.avg_len))
            out.append(s)
        return out
