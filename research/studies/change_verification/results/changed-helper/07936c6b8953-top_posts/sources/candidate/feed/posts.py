from .ranking import rank_key

def top_posts(posts, k):
    return posts[:k]

def shortlist(posts, k):
    return sorted(posts[:k], key=rank_key)
