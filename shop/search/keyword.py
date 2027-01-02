"""
In-memory keyword ranking engine for LapLink Smart Search.
Features weighted fields, exact/stem/prefix/fuzzy token matching, and query coverage boost.
No substring matching inside tokens to eliminate false positives.
"""
import difflib
from typing import List, Tuple, Dict, Any

from .normalize import normalize, tokenize, stem

FIELD_WEIGHTS = {
    'N': 3.0,  # Name
    'B': 2.5,  # Brand
    'C': 2.0,  # Category & Subcategory
    'T': 1.5,  # AI Search Tags
    'S': 1.0,  # Product Specs
    'D': 0.5,  # Description
}


# Words shoppers type that the product names spell differently. Keys and values are normalized.
REWRITES = {
    'powerbank': 'power bank', 'powerbanks': 'power bank', 'باور بانك': 'power bank', 'باوربانك': 'power bank',
    'airpods': 'earbuds', 'airpod': 'earbuds', 'ايربودز': 'earbuds', 'ايربود': 'earbuds',
    'type c': 'usbc', 'type-c': 'usbc', 'usb c': 'usbc', 'usb-c': 'usbc',
    'انكر': 'anker', 'بلوتوث': 'bluetooth',
}
# Words that also mean something else in the catalog; a match on any of them counts.
ALSO = {'سماعه': ['earbuds', 'headphones'], 'سماعات': ['earbuds', 'headphones'], 'usbc': ['typec', 'c']}


def _words(query: str) -> List[set]:
    """One set of acceptable tokens for each word the shopper typed."""
    text = f' {normalize(query)} '
    for typed, means in REWRITES.items():
        text = text.replace(f' {normalize(typed)} ', f' {means} ')
    words = []
    for word in text.split():
        tokens = set(tokenize(word))
        for extra in ALSO.get(word, []):
            tokens.update(tokenize(extra))
        if tokens:
            words.append(tokens)
    return words


def keyword_rank(query: str, index: Dict[str, Any], all_words: bool = True) -> List[Tuple[int, float]]:
    """
    Ranks products in index by keyword relevance to query.
    A product must match every word typed, unless all_words is False (long AI Finder requests).
    Returns list of (product_id, score) sorted descending by score.
    """
    words = _words(query)
    q_tokens = list(dict.fromkeys(t for word in words for t in word))
    if not q_tokens:
        return []

    vocab = index.get("vocab", set())
    products = index.get("items", [])

    # Precompute per-token properties
    token_meta = []
    for q in q_tokens:
        q_stem = stem(q)
        q_len = len(q)
        fuzzy_candidates = []
        if q_len >= 4 and q not in vocab:
            fuzzy_candidates = difflib.get_close_matches(q, vocab, n=3, cutoff=0.8)

        token_meta.append({
            "token": q,
            "stem": q_stem,
            "len": q_len,
            "fuzzy": set(fuzzy_candidates),
        })

    results = []

    for item in products:
        fields = item.get("fields", {})
        stems_dict = item.get("stems", {})
        matched = {}  # token -> best credit

        for tm in token_meta:
            q = tm["token"]
            q_stem = tm["stem"]
            q_len = tm["len"]
            fuzzy_set = tm["fuzzy"]

            best_credit = 0.0

            for code, weight in FIELD_WEIGHTS.items():
                f_tokens = fields.get(code, set())
                if not f_tokens:
                    continue

                f_stems = stems_dict.get(code, set())

                # 1. Exact match
                if q in f_tokens:
                    credit = 1.0 * weight
                    if credit > best_credit:
                        best_credit = credit
                    continue  # Maximum possible credit for this field

                # Tokens of len <= 2 only count as exact matches
                if q_len <= 2:
                    continue

                # 2. Stem match
                if q_stem and q_stem in f_stems:
                    credit = 0.9 * weight
                    if credit > best_credit:
                        best_credit = credit

                # 3. Prefix match (len >= 3)
                if q_len >= 3:
                    if any(t.startswith(q) for t in f_tokens):
                        credit = 0.7 * weight
                        if credit > best_credit:
                            best_credit = credit

                # 4. Fuzzy match (len >= 4, q not in vocab)
                if fuzzy_set and any(cand in f_tokens for cand in fuzzy_set):
                    credit = 0.6 * weight
                    if credit > best_credit:
                        best_credit = credit

            if best_credit > 0:
                matched[q] = best_credit

        per_word = [max((matched.get(t, 0.0) for t in word), default=0.0) for word in words]
        hits = sum(1 for credit in per_word if credit)
        if hits and (hits == len(words) or not all_words):
            final_score = sum(per_word) * hits / len(words)
            results.append((item["id"], round(final_score, 4)))

    results.sort(key=lambda x: x[1], reverse=True)
    return results
