---- MODULE meets_b_inductive ----
(* Written by rattle2tla.py; do not edit. *)
EXTENDS RattlePrelude

VARIABLES pc, fault, keys, k, result, n, m, i, bound_i, j, bound_j
vars == <<pc, fault, keys, k, result, n, m, i, bound_i, j, bound_j>>

Spec_Sorted(l_) == Pairwise(LAMBDA a_, b_ : (a_ <= b_), l_)
Spec_Separated(p_, t_) == (\A a_ \in Nats : (Mem(a_, p_) => (\A b_ \in Nats : (Mem(b_, t_) => (a_ <= b_)))))
Spec_B(xs_, k_) == (Spec_Sorted(Take(k_, xs_)) /\ Spec_Separated(Take(k_, xs_), Drop(k_, xs_)))

Entry ==
  /\ pc = "L36_14"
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
  /\ pc = "L40_8"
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
  /\ pc = "L49_2"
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

L36_14 ==   \* line 36
  /\ pc = "L36_14"
  /\ pc' = ("L37_13") /\ n' = Len(keys) /\ UNCHANGED <<fault, keys, k, result, m, i, bound_i, j, bound_j>>

L37_13 ==   \* line 37
  /\ pc = "L37_13"
  /\ pc' = ("L39_12") /\ m' = (IF (k < n) THEN k ELSE n) /\ UNCHANGED <<fault, keys, k, result, n, i, bound_i, j, bound_j>>

L39_12 ==   \* line 39
  /\ pc = "L39_12"
  /\ pc' = ("L40_8") /\ i' = 1 /\ UNCHANGED <<fault, keys, k, result, n, m, bound_i, j, bound_j>>

L40_8 ==   \* line 40
  /\ pc = "L40_8"
  /\ pc' = (IF (i < m) THEN "L41_11" ELSE "L47_7") /\ bound_i' = (IF (i < m) THEN Monus(m, i) ELSE Undef) /\ UNCHANGED <<fault, keys, k, result, n, m, i, j, bound_j>>

L41_11 ==   \* line 41
  /\ pc = "L41_11"
  /\ IF ~(i >= 1)
     THEN pc' = "fault" /\ fault' = "subtraction below zero, line 41" /\ UNCHANGED <<keys, k, result, n, m, i, bound_i, j, bound_j>>
     ELSE IF ~((i - 1) < Len(keys))
        THEN pc' = "fault" /\ fault' = "index out of bounds, line 41" /\ UNCHANGED <<keys, k, result, n, m, i, bound_i, j, bound_j>>
        ELSE IF ~(i < Len(keys))
           THEN pc' = "fault" /\ fault' = "index out of bounds, line 41" /\ UNCHANGED <<keys, k, result, n, m, i, bound_i, j, bound_j>>
           ELSE (pc' = (IF (keys[(i - 1) + 1] > keys[i + 1]) THEN "L42_10" ELSE "L44_9") /\ UNCHANGED <<fault, keys, k, result, n, m, i, bound_i, j, bound_j>>)

L42_10 ==   \* line 42
  /\ pc = "L42_10"
  /\ pc' = ("done") /\ result' = FALSE /\ UNCHANGED <<fault, keys, k, n, m, i, bound_i, j, bound_j>>

L44_9 ==   \* line 44
  /\ pc = "L44_9"
  /\ IF ~(i + 1 <= UMax)
     THEN pc' = "fault" /\ fault' = "overflow, line 44" /\ UNCHANGED <<keys, k, result, n, m, i, bound_i, j, bound_j>>
     ELSE (pc' = ("L40_8") /\ i' = (i + 1) /\ UNCHANGED <<fault, keys, k, result, n, m, bound_i, j, bound_j>>)

L47_7 ==   \* line 47
  /\ pc = "L47_7"
  /\ pc' = (IF (m > 0) THEN "L48_6" ELSE "L56_1") /\ UNCHANGED <<fault, keys, k, result, n, m, i, bound_i, j, bound_j>>

L48_6 ==   \* line 48
  /\ pc = "L48_6"
  /\ pc' = ("L49_2") /\ j' = m /\ UNCHANGED <<fault, keys, k, result, n, m, i, bound_i, bound_j>>

L49_2 ==   \* line 49
  /\ pc = "L49_2"
  /\ pc' = (IF (j < n) THEN "L50_5" ELSE "L56_1") /\ bound_j' = (IF (j < n) THEN Monus(n, j) ELSE Undef) /\ UNCHANGED <<fault, keys, k, result, n, m, i, bound_i, j>>

L50_5 ==   \* line 50
  /\ pc = "L50_5"
  /\ IF ~(m >= 1)
     THEN pc' = "fault" /\ fault' = "subtraction below zero, line 50" /\ UNCHANGED <<keys, k, result, n, m, i, bound_i, j, bound_j>>
     ELSE IF ~((m - 1) < Len(keys))
        THEN pc' = "fault" /\ fault' = "index out of bounds, line 50" /\ UNCHANGED <<keys, k, result, n, m, i, bound_i, j, bound_j>>
        ELSE IF ~(j < Len(keys))
           THEN pc' = "fault" /\ fault' = "index out of bounds, line 50" /\ UNCHANGED <<keys, k, result, n, m, i, bound_i, j, bound_j>>
           ELSE (pc' = (IF (keys[(m - 1) + 1] > keys[j + 1]) THEN "L51_4" ELSE "L53_3") /\ UNCHANGED <<fault, keys, k, result, n, m, i, bound_i, j, bound_j>>)

L51_4 ==   \* line 51
  /\ pc = "L51_4"
  /\ pc' = ("done") /\ result' = FALSE /\ UNCHANGED <<fault, keys, k, n, m, i, bound_i, j, bound_j>>

L53_3 ==   \* line 53
  /\ pc = "L53_3"
  /\ IF ~(j + 1 <= UMax)
     THEN pc' = "fault" /\ fault' = "overflow, line 53" /\ UNCHANGED <<keys, k, result, n, m, i, bound_i, j, bound_j>>
     ELSE (pc' = ("L49_2") /\ j' = (j + 1) /\ UNCHANGED <<fault, keys, k, result, n, m, i, bound_i, bound_j>>)

L56_1 ==   \* line 56
  /\ pc = "L56_1"
  /\ pc' = ("done") /\ result' = TRUE /\ UNCHANGED <<fault, keys, k, n, m, i, bound_i, j, bound_j>>

Next ==
  \/ L36_14
  \/ L37_13
  \/ L39_12
  \/ L40_8
  \/ L41_11
  \/ L42_10
  \/ L44_9
  \/ L47_7
  \/ L48_6
  \/ L49_2
  \/ L50_5
  \/ L51_4
  \/ L53_3
  \/ L56_1

Spec == Init /\ [][Next]_vars

NoFault == pc # "fault"
Ensures == pc = "done" => (((result = TRUE) <=> Spec_B(keys, k)))
Invariant_i == pc = "L40_8" => ((n = Len(keys)) /\ (Take(m, keys) = Take(k, keys)) /\ (m <= n) /\ (1 <= i) /\ Spec_Sorted(Take(i, keys)))
Measure_i == pc = "L40_8" /\ bound_i # Undef => Monus(m, i) < bound_i
Invariant_j == pc = "L49_2" => ((n = Len(keys)) /\ (Take(m, keys) = Take(k, keys)) /\ (0 < m) /\ (m <= j) /\ Spec_Sorted(Take(m, keys)) /\ Spec_Separated(Take(m, keys), Drop(m, Take(j, keys))))
Measure_j == pc = "L49_2" /\ bound_j # Undef => Monus(n, j) < bound_j
====
