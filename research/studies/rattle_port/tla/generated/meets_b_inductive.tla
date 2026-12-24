---- MODULE meets_b_inductive ----
(* Written by rattle2tla.py; do not edit. *)
EXTENDS RattlePrelude

VARIABLES pc, fault, keys, k, result, n, m, i, bound_i, j, bound_j
vars == <<pc, fault, keys, k, result, n, m, i, bound_i, j, bound_j>>

Spec_Sorted(l_) == Pairwise(LAMBDA a_, b_ : (a_ <= b_), l_)
Spec_Separated(p_, t_) == (\A a_ \in Nats : (Mem(a_, p_) => (\A b_ \in Nats : (Mem(b_, t_) => (a_ <= b_)))))
Spec_B(xs_, k_) == (Spec_Sorted(Take(k_, xs_)) /\ Spec_Separated(Take(k_, xs_), Drop(k_, xs_)))
Spec_Top(xs_, k_, out_) == (\E rest_ \in Lists : (Perm(xs_, (out_ \o rest_)) /\ Spec_Sorted(out_) /\ Spec_Separated(out_, rest_) /\ (Len(out_) = Min(k_, Len(xs_)))))

Entry ==
  /\ pc = "L37_14"
  /\ fault = "none"
  /\ keys \in Lists
  /\ k \in Nats
  /\ result = Undef
  /\ n = Undef
  /\ m = Undef
  /\ i = Undef
  /\ bound_i = Undef
  /\ j = Undef
  /\ bound_j = Undef

Head_i ==
  /\ pc = "L41_8"
  /\ fault = "none"
  /\ keys \in Lists
  /\ k \in Nats
  /\ n \in Nats
  /\ (n = Len(keys))
  /\ m \in Nats
  /\ (Take(m, keys) = Take(k, keys))
  /\ (m <= n)
  /\ i \in Nats
  /\ (1 <= i)
  /\ Spec_Sorted(Take(i, keys))
  /\ result = Undef
  /\ bound_i = Undef
  /\ j = Undef
  /\ bound_j = Undef

Head_j ==
  /\ pc = "L50_2"
  /\ fault = "none"
  /\ keys \in Lists
  /\ k \in Nats
  /\ n \in Nats
  /\ (n = Len(keys))
  /\ m \in Nats
  /\ (Take(m, keys) = Take(k, keys))
  /\ (0 < m)
  /\ Spec_Sorted(Take(m, keys))
  /\ i \in Nats
  /\ j \in Nats
  /\ (m <= j)
  /\ Spec_Separated(Take(m, keys), Drop(m, Take(j, keys)))
  /\ result = Undef
  /\ bound_i = Undef
  /\ bound_j = Undef

Init == Entry \/ Head_i \/ Head_j

L37_14 ==   \* line 37
  /\ pc = "L37_14"
  /\ pc' = ("L38_13") /\ n' = Len(keys) /\ UNCHANGED <<fault, keys, k, result, m, i, bound_i, j, bound_j>>

L38_13 ==   \* line 38
  /\ pc = "L38_13"
  /\ pc' = ("L40_12") /\ m' = (IF (k < n) THEN k ELSE n) /\ UNCHANGED <<fault, keys, k, result, n, i, bound_i, j, bound_j>>

L40_12 ==   \* line 40
  /\ pc = "L40_12"
  /\ pc' = ("L41_8") /\ i' = 1 /\ UNCHANGED <<fault, keys, k, result, n, m, bound_i, j, bound_j>>

L41_8 ==   \* line 41
  /\ pc = "L41_8"
  /\ pc' = (IF (i < m) THEN "L42_11" ELSE "L48_7") /\ bound_i' = (IF (i < m) THEN Monus(m, i) ELSE Undef) /\ UNCHANGED <<fault, keys, k, result, n, m, i, j, bound_j>>

L42_11 ==   \* line 42
  /\ pc = "L42_11"
  /\ IF ~(i >= 1)
     THEN pc' = "fault" /\ fault' = "subtraction below zero, line 42" /\ UNCHANGED <<keys, k, result, n, m, i, bound_i, j, bound_j>>
     ELSE IF ~((i - 1) < Len(keys))
        THEN pc' = "fault" /\ fault' = "index out of bounds, line 42" /\ UNCHANGED <<keys, k, result, n, m, i, bound_i, j, bound_j>>
        ELSE IF ~(i < Len(keys))
           THEN pc' = "fault" /\ fault' = "index out of bounds, line 42" /\ UNCHANGED <<keys, k, result, n, m, i, bound_i, j, bound_j>>
           ELSE (pc' = (IF (keys[(i - 1) + 1] > keys[i + 1]) THEN "L43_10" ELSE "L45_9") /\ UNCHANGED <<fault, keys, k, result, n, m, i, bound_i, j, bound_j>>)

L43_10 ==   \* line 43
  /\ pc = "L43_10"
  /\ pc' = ("done") /\ result' = FALSE /\ UNCHANGED <<fault, keys, k, n, m, i, bound_i, j, bound_j>>

L45_9 ==   \* line 45
  /\ pc = "L45_9"
  /\ IF ~(i + 1 <= UMax)
     THEN pc' = "fault" /\ fault' = "overflow, line 45" /\ UNCHANGED <<keys, k, result, n, m, i, bound_i, j, bound_j>>
     ELSE (pc' = ("L41_8") /\ i' = (i + 1) /\ UNCHANGED <<fault, keys, k, result, n, m, bound_i, j, bound_j>>)

L48_7 ==   \* line 48
  /\ pc = "L48_7"
  /\ pc' = (IF (m > 0) THEN "L49_6" ELSE "L57_1") /\ UNCHANGED <<fault, keys, k, result, n, m, i, bound_i, j, bound_j>>

L49_6 ==   \* line 49
  /\ pc = "L49_6"
  /\ pc' = ("L50_2") /\ j' = m /\ UNCHANGED <<fault, keys, k, result, n, m, i, bound_i, bound_j>>

L50_2 ==   \* line 50
  /\ pc = "L50_2"
  /\ pc' = (IF (j < n) THEN "L51_5" ELSE "L57_1") /\ bound_j' = (IF (j < n) THEN Monus(n, j) ELSE Undef) /\ UNCHANGED <<fault, keys, k, result, n, m, i, bound_i, j>>

L51_5 ==   \* line 51
  /\ pc = "L51_5"
  /\ IF ~(m >= 1)
     THEN pc' = "fault" /\ fault' = "subtraction below zero, line 51" /\ UNCHANGED <<keys, k, result, n, m, i, bound_i, j, bound_j>>
     ELSE IF ~((m - 1) < Len(keys))
        THEN pc' = "fault" /\ fault' = "index out of bounds, line 51" /\ UNCHANGED <<keys, k, result, n, m, i, bound_i, j, bound_j>>
        ELSE IF ~(j < Len(keys))
           THEN pc' = "fault" /\ fault' = "index out of bounds, line 51" /\ UNCHANGED <<keys, k, result, n, m, i, bound_i, j, bound_j>>
           ELSE (pc' = (IF (keys[(m - 1) + 1] > keys[j + 1]) THEN "L52_4" ELSE "L54_3") /\ UNCHANGED <<fault, keys, k, result, n, m, i, bound_i, j, bound_j>>)

L52_4 ==   \* line 52
  /\ pc = "L52_4"
  /\ pc' = ("done") /\ result' = FALSE /\ UNCHANGED <<fault, keys, k, n, m, i, bound_i, j, bound_j>>

L54_3 ==   \* line 54
  /\ pc = "L54_3"
  /\ IF ~(j + 1 <= UMax)
     THEN pc' = "fault" /\ fault' = "overflow, line 54" /\ UNCHANGED <<keys, k, result, n, m, i, bound_i, j, bound_j>>
     ELSE (pc' = ("L50_2") /\ j' = (j + 1) /\ UNCHANGED <<fault, keys, k, result, n, m, i, bound_i, bound_j>>)

L57_1 ==   \* line 57
  /\ pc = "L57_1"
  /\ pc' = ("done") /\ result' = TRUE /\ UNCHANGED <<fault, keys, k, n, m, i, bound_i, j, bound_j>>

Next ==
  \/ L37_14
  \/ L38_13
  \/ L40_12
  \/ L41_8
  \/ L42_11
  \/ L43_10
  \/ L45_9
  \/ L48_7
  \/ L49_6
  \/ L50_2
  \/ L51_5
  \/ L52_4
  \/ L54_3
  \/ L57_1

Spec == Init /\ [][Next]_vars

NoFault == pc # "fault"
Ensures == pc = "done" => (((result = TRUE) <=> Spec_B(keys, k)))
Invariant_i == pc = "L41_8" => ((n = Len(keys)) /\ (Take(m, keys) = Take(k, keys)) /\ (m <= n) /\ (1 <= i) /\ Spec_Sorted(Take(i, keys)))
Measure_i == pc = "L41_8" /\ bound_i # Undef => Monus(m, i) < bound_i
Invariant_j == pc = "L50_2" => ((n = Len(keys)) /\ (Take(m, keys) = Take(k, keys)) /\ (0 < m) /\ (m <= j) /\ Spec_Sorted(Take(m, keys)) /\ Spec_Separated(Take(m, keys), Drop(m, Take(j, keys))))
Measure_j == pc = "L50_2" /\ bound_j # Undef => Monus(n, j) < bound_j
====
