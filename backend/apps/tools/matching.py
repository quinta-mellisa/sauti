"""Fuzzy matching of names/codes the user typed against BC records."""
import difflib


def find(query: str, rows: list, number_key: str, name_key: str, limit: int = 5):
    """Returns (best_match_or_None, candidates). Ambiguous when several score close to the best.

    Exact number match wins outright. Otherwise score = best of name substring / similarity ratio.
    """
    q = (query or "").strip().lower()
    if not q:
        return None, []
    for r in rows:
        if str(r.get(number_key, "")).lower() == q:
            return r, [r]
    scored = []
    for r in rows:
        name = str(r.get(name_key, "")).strip().lower()
        score = 0.95 if q in name else difflib.SequenceMatcher(None, q, name).ratio()
        for word in name.split():  # 'twiga' should match 'Twiga Distributors'
            score = max(score, difflib.SequenceMatcher(None, q, word).ratio())
        if score >= 0.6:
            scored.append((score, r))
    scored.sort(key=lambda s: s[0], reverse=True)
    if not scored:
        return None, []
    close = [r for s, r in scored if s >= scored[0][0] - 0.05][:limit]
    return (close[0] if len(close) == 1 else None), close


def clarify(kind: str, query: str, candidates: list, name_key: str, number_key: str):
    """A result telling the agent to ask the user which one they meant."""
    if not candidates:
        return {"found": False, "message": f"No {kind} matching '{query}' was found."}
    return {"found": False, "needs_clarification": True,
            "message": f"Several {kind}s match '{query}'. Ask the user which one.",
            "options": [f"{str(c.get(name_key)).strip()} ({c.get(number_key)})" for c in candidates]}
