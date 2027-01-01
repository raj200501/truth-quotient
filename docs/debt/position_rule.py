"""What giving a list item its position must get right under two inserts at once (django-positions): the shift of the other items and the placing of the new one must be one locked step, or two items end up sharing a position.

  tq debt docs/debt/position_rule.py --against docs/debt/position_never.py

Two items are inserted at the same position at the same time.  `free_at_target` is whether the target slot is free for an item when it looks.
`both_take_slot` is the unlocked way (as django-positions does: shift others with `F()+1` then set my own position, no lock): both items see the slot free and both take it, so they share it.  `both_take_slot_locked` is the safe way: the first to take the slot does the shift-and-place in one locked step, so the second sees it taken and is placed after."""


def both_take_slot(free: bool) -> bool:
    first_sees = free
    second_sees = free          # both look before either has placed itself (no lock)
    first_takes = first_sees
    second_takes = second_sees
    return first_takes and second_takes


def both_take_slot_locked(free: bool) -> bool:
    first_takes = free
    free_after = False if first_takes else free   # the locked step places the first and the slot is taken
    second_takes = free_after
    return first_takes and second_takes
