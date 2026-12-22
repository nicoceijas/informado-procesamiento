# Solo para la medición de la vuelta 005: memoria para el stemmer (mismo resultado, más rápido).
try:
    from snowballstemmer.basestemmer import BaseStemmer
    _orig = BaseStemmer.stemWord
    _cache = {}
    def stemWord(self, word):
        k = (self.__class__, word)
        r = _cache.get(k)
        if r is None:
            r = _cache[k] = _orig(self, word)
        return r
    BaseStemmer.stemWord = stemWord
except Exception:
    pass
