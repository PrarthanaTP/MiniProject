"""Small dependency-free BM25 so search works with no embedding model installed."""
import math
import re
from collections import Counter

STOP = {
    "the", "is", "an", "of", "to", "in", "and", "or", "how", "what", "where", "does", "do", "this",
    "that", "for", "with", "it", "are", "be", "on", "as", "by", "from", "which", "why", "when", "can",
    "me", "my", "we", "there", "app", "code", "file", "files",
}
_CAMEL = re.compile(r"[A-Z]+(?![a-z])|[A-Z]?[a-z]+|\d+")


def tokenize(text: str) -> list[str]:
    toks = []
    for word in re.findall(r"[A-Za-z0-9_]+", text):
        for part in word.split("_"):
            toks += [t.lower() for t in _CAMEL.findall(part)]
        toks.append(word.lower())
    return [t for t in toks if len(t) > 1 and t not in STOP]


class BM25:
    def __init__(self, docs: list[str], k1: float = 1.5, b: float = 0.75):
        self.k1, self.b = k1, b
        self.tf = [Counter(tokenize(d)) for d in docs]
        self.len = [sum(c.values()) for c in self.tf]
        self.avg = (sum(self.len) / len(docs)) if docs else 1.0
        df = Counter()
        for c in self.tf:
            df.update(c.keys())
        n = len(docs)
        self.idf = {t: math.log(1 + (n - v + 0.5) / (v + 0.5)) for t, v in df.items()}

    def search(self, query: str, k: int = 8) -> list[tuple[int, float]]:
        q = set(tokenize(query))
        scored = []
        for i, tf in enumerate(self.tf):
            s = 0.0
            for t in q:
                f = tf.get(t)
                if f:
                    s += self.idf[t] * f * (self.k1 + 1) / (f + self.k1 * (1 - self.b + self.b * self.len[i] / self.avg))
            if s > 0:
                scored.append((i, s))
        scored.sort(key=lambda x: -x[1])
        return scored[:k]
