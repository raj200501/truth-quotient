from .ranking import rank_key

def top_posts(posts, k):
    ranked = sorted(posts, key=rank_key)
    return ranked[:k]

def shortlist(posts, k):
    return sorted(posts, key=rank_key)[:k]
