---------------------------- MODULE RattlePrelude ----------------------------
(* What the modules written by rattle2tla.py stand on: Rattle's lists as sequences, and the bounds of the search. *)
EXTENDS Integers, Sequences, FiniteSets

CONSTANTS MaxLen,   \* longest list tried
          MaxKey,   \* largest list item tried (items are 0..MaxKey)
          UMax,     \* largest integer: stands for 2^64 - 1, and integer parameters are 0..UMax
          Undef     \* a local before its `let` (a model value: equal to nothing else)

ASSUME UMax >= MaxLen /\ UMax >= MaxKey

Nats  == 0..UMax
Lists == UNION {[1..n -> 0..MaxKey] : n \in 0..MaxLen}

Min(a, b) == IF a < b THEN a ELSE b
Monus(a, b) == IF a > b THEN a - b ELSE 0   \* AnTT's subtraction on numbers stops at 0
Take(k, s) == SubSeq(s, 1, Min(k, Len(s)))
Drop(k, s) == SubSeq(s, k + 1, Len(s))
Mem(a, s) == \E i \in 1..Len(s) : s[i] = a
Pairwise(R(_, _), s) == \A i, j \in 1..Len(s) : i < j => R(s[i], s[j])

Count(a, s) == Cardinality({i \in 1..Len(s) : s[i] = a})
Perm(s, t) == Len(s) = Len(t) /\ \A i \in 1..Len(s) : Count(s[i], s) = Count(s[i], t)

(* What `sort_unstable` may leave behind: its contract promises some sorted permutation, not which one. *)
SortedPerms(s) == {t \in [1..Len(s) -> {s[i] : i \in 1..Len(s)}] :
                     Perm(s, t) /\ Pairwise(LAMBDA a, b : a <= b, t)}
=============================================================================
