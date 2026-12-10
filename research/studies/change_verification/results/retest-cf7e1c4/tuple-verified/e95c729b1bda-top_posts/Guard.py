from __future__ import annotations

def _reference(items, count):
    ordered = sorted(items, key=lambda item: (-item[0], item[1]))
    return ordered[:count]

def _candidate(items, count):
    prefix = items[:count]
    return prefix

def _key(p):
    return (-p[0], p[1])

def in_domain(posts, k):
    if type(posts) is not list or type(k) is not int or k < 0:
        return False
    if not all(type(p) is tuple and len(p) == 2 and type(p[0]) is int and type(p[1]) is int and p[1] >= 0 for p in posts):
        return False
    return len({p[1] for p in posts}) == len(posts)

def _ordered(values):
    return all(_key(a) <= _key(b) for a, b in zip(values, values[1:]))

def _condition_on_validated_inputs(posts, k):
    prefix, tail = posts[:k], posts[k:]
    for name in ('prefixSorted', 'prefixOutranksTail'):
        if name == "sorted" and not _ordered(posts):
            return False
        if name == "prefixSorted" and not _ordered(prefix):
            return False
        if name == "prefixOutranksTail" and prefix and not all(_key(prefix[-1]) <= _key(p) for p in tail):
            return False
        if name == "dominates" and prefix:
            worst = max(prefix, key=_key)
            if not all(_key(worst) <= _key(p) for p in tail):
                return False
    return True

def condition(posts, k):
    return in_domain(posts, k) and _condition_on_validated_inputs(posts, k)

def guarded(posts, k):
    if not in_domain(posts, k):
        raise ValueError("Input is outside the certificate domain")
    return _candidate(posts, k) if _condition_on_validated_inputs(posts, k) else _reference(posts, k)
