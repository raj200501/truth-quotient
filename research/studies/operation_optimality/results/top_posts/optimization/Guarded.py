from __future__ import annotations

def _reference(posts, k):

    def rank_key(post):
        return (-post['score'], post['id'])
    ranked = sorted(posts, key=rank_key)
    return ranked[:k]

def _candidate(posts, k):
    return posts[:k]

def _key(p):
    return (-p['score'], p['id'])

def in_domain(posts, k):
    if type(posts) is not list or type(k) is not int or k < 0:
        return False
    if not all(type(p) is dict and set(p) == {'score', 'id'} and type(p['score']) is int and type(p['id']) is int and p['id'] >= 0 for p in posts):
        return False
    return len({p['id'] for p in posts}) == len(posts)

def _ordered(values):
    return all(_key(values[i-1]) <= _key(values[i]) for i in range(1, len(values)))

def _condition_on_validated_inputs(posts, k):
    m = min(k, len(posts))
    for name in ('prefixSorted', 'prefixOutranksTail'):
        if name == "sorted" and not _ordered(posts):
            return False
        if name == "prefixSorted" and not all(_key(posts[i-1]) <= _key(posts[i]) for i in range(1, m)):
            return False
        if name == "prefixOutranksTail" and m and not all(_key(posts[m-1]) <= _key(posts[i]) for i in range(m, len(posts))):
            return False
        if name == "dominates" and m:
            worst = posts[max(range(m), key=lambda i: _key(posts[i]))]
            if not all(_key(worst) <= _key(posts[i]) for i in range(m, len(posts))):
                return False
    return True

def condition(posts, k):
    return in_domain(posts, k) and _condition_on_validated_inputs(posts, k)

def guarded(posts, k):
    if not in_domain(posts, k):
        raise ValueError("Input is outside the certificate domain")
    return _candidate(posts, k) if _condition_on_validated_inputs(posts, k) else _reference(posts, k)
