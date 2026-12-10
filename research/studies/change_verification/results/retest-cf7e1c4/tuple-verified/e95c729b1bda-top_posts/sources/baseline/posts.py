def top_posts(items, count):
    ordered = sorted(items, key=lambda item: (-item[0], item[1]))
    return ordered[:count]
