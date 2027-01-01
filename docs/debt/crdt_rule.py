"""Why two replicas converge no matter what order updates arrive (pycrdt / a CRDT): the winner of a conflict is decided by a fixed total order on the updates (timestamp, then replica id), which is the same whichever order they are applied -- not by "whoever was applied last".

  tq debt docs/debt/crdt_rule.py --against docs/debt/crdt_never.py

`a_wins` is whether replica A's update beats B's under the fixed total order.  Each function returns whether the two replicas can end in different states (diverge) after applying both updates in opposite orders.
`diverges_total_order` decides the winner by the fixed total order, so both application orders keep the same winner and the replicas agree.  `diverges_last_writer` keeps whichever update was applied last, so the two orders keep different winners and the replicas diverge."""


def diverges_total_order(a_wins: bool) -> bool:
    order1 = a_wins           # A-then-B: the total order still picks the same winner
    order2 = a_wins           # B-then-A: same total order, same winner
    return (order1 and not order2) or (order2 and not order1)


def diverges_last_writer(a_wins: bool) -> bool:
    order1 = False            # A-then-B keeps B (applied last)
    order2 = True             # B-then-A keeps A (applied last)
    return (order1 and not order2) or (order2 and not order1)
