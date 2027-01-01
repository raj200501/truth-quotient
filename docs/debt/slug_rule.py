"""What giving new content a unique slug must get right under two creates at once (django-autoslug): checking that a slug is free and then using it is not enough unless a database constraint also holds, or two items get the same slug.

  tq debt docs/debt/slug_rule.py --against docs/debt/slug_never.py

`taken` is whether the slug is already used when a create looks.
`both_use` is autoslug's way with `unique_with`: each create queries for the slug, finds it free, and uses it, with no lock and (for partial uniqueness) no database constraint -- so two creates both see it free and both use it.  `both_use_constrained` is the safe way: a database unique index makes the second insert fail instead of duplicating (the caller then picks the next number)."""


def both_use(taken: bool) -> bool:
    first_sees = taken
    second_sees = taken          # both query before either has inserted (no lock, no constraint)
    first_uses = not first_sees
    second_uses = not second_sees
    return first_uses and second_uses


def both_use_constrained(taken: bool) -> bool:
    first_uses = not taken
    taken_after = True if first_uses else taken   # the unique index: the slug is taken the instant the first inserts
    second_uses = not taken_after
    return first_uses and second_uses
