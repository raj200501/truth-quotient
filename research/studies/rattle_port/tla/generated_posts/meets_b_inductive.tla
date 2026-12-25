---- MODULE meets_b_inductive ----
(* Written by rattle2tla.py; do not edit. *)
EXTENDS RattlePrelude

VARIABLES pc, fault, posts, k, result, n, m, i, bound_i, j, bound_j
vars == <<pc, fault, posts, k, result, n, m, i, bound_i, j, bound_j>>

Spec_Before(a_, b_) == ((b_[1] < a_[1]) \/ ((a_[1] = b_[1]) /\ (a_[2] <= b_[2])))
Spec_Sorted(l_) == Pairwise(Spec_Before, l_)
Spec_Separated(p_, t_) == (\A a_ \in Posts : (Mem(a_, p_) => (\A b_ \in Posts : (Mem(b_, t_) => Spec_Before(a_, b_)))))
Spec_B(xs_, k_) == (Spec_Sorted(Take(k_, xs_)) /\ Spec_Separated(Take(k_, xs_), Drop(k_, xs_)))
Spec_Top(xs_, k_, out_) == (\E rest_ \in PostLists : (Perm(xs_, (out_ \o rest_)) /\ Spec_Sorted(out_) /\ Spec_Separated(out_, rest_) /\ (Len(out_) = Min(k_, Len(xs_)))))
Spec_ahead(a_, b_) == (Less(b_[1], a_[1]) \/ (Same(a_[1], b_[1]) /\ Less(a_[2], b_[2])))
Spec_order(a_, b_) == ByTests(Spec_ahead(a_, b_), Spec_ahead(b_, a_))

Entry ==
  /\ pc = "L41_14"
  /\ fault = "none"
  /\ posts \in PostLists
  /\ k \in Nats
  /\ result = Undef
  /\ n = Undef
  /\ m = Undef
  /\ i = Undef
  /\ bound_i = Undef
  /\ j = Undef
  /\ bound_j = Undef

Head_i ==
  /\ pc = "L44_8"
  /\ fault = "none"
  /\ posts \in PostLists
  /\ k \in Nats
  /\ n \in Nats
  /\ (n = Len(posts))
  /\ m \in Nats
  /\ (Take(m, posts) = Take(k, posts))
  /\ (m <= n)
  /\ i \in Nats
  /\ (1 <= i)
  /\ Spec_Sorted(Take(i, posts))
  /\ result = Undef
  /\ bound_i = Undef
  /\ j = Undef
  /\ bound_j = Undef

Head_j ==
  /\ pc = "L52_2"
  /\ fault = "none"
  /\ posts \in PostLists
  /\ k \in Nats
  /\ n \in Nats
  /\ (n = Len(posts))
  /\ m \in Nats
  /\ (Take(m, posts) = Take(k, posts))
  /\ (0 < m)
  /\ Spec_Sorted(Take(m, posts))
  /\ i \in Nats
  /\ j \in Nats
  /\ (m <= j)
  /\ Spec_Separated(Take(m, posts), Drop(m, Take(j, posts)))
  /\ result = Undef
  /\ bound_i = Undef
  /\ bound_j = Undef

Init == Entry \/ Head_i \/ Head_j

L41_14 ==   \* line 41
  /\ pc = "L41_14"
  /\ pc' = ("L42_13") /\ n' = Len(posts) /\ UNCHANGED <<fault, posts, k, result, m, i, bound_i, j, bound_j>>

L42_13 ==   \* line 42
  /\ pc = "L42_13"
  /\ pc' = ("L43_12") /\ m' = (IF (k < n) THEN k ELSE n) /\ UNCHANGED <<fault, posts, k, result, n, i, bound_i, j, bound_j>>

L43_12 ==   \* line 43
  /\ pc = "L43_12"
  /\ pc' = ("L44_8") /\ i' = 1 /\ UNCHANGED <<fault, posts, k, result, n, m, bound_i, j, bound_j>>

L44_8 ==   \* line 44
  /\ pc = "L44_8"
  /\ pc' = (IF (i < m) THEN "L45_11" ELSE "L50_7") /\ bound_i' = (IF (i < m) THEN Monus(m, i) ELSE Undef) /\ UNCHANGED <<fault, posts, k, result, n, m, i, j, bound_j>>

L45_11 ==   \* line 45
  /\ pc = "L45_11"
  /\ IF ~(i >= 1)
     THEN pc' = "fault" /\ fault' = "subtraction below zero, line 45" /\ UNCHANGED <<posts, k, result, n, m, i, bound_i, j, bound_j>>
     ELSE IF ~((i - 1) < Len(posts))
        THEN pc' = "fault" /\ fault' = "index out of bounds, line 45" /\ UNCHANGED <<posts, k, result, n, m, i, bound_i, j, bound_j>>
        ELSE IF ~(i < Len(posts))
           THEN pc' = "fault" /\ fault' = "index out of bounds, line 45" /\ UNCHANGED <<posts, k, result, n, m, i, bound_i, j, bound_j>>
           ELSE IF ~(Cardinality({r_ \in BOOLEAN : ((r_ = TRUE) <=> Spec_Before(posts[(i - 1) + 1], posts[i + 1]))}) = 1)
              THEN pc' = "fault" /\ fault' = "before's contract does not fix its result, line 45" /\ UNCHANGED <<posts, k, result, n, m, i, bound_i, j, bound_j>>
              ELSE (pc' = (IF ~((CHOOSE r_ \in BOOLEAN : ((r_ = TRUE) <=> Spec_Before(posts[(i - 1) + 1], posts[i + 1])))) THEN "L46_10" ELSE "L48_9") /\ UNCHANGED <<fault, posts, k, result, n, m, i, bound_i, j, bound_j>>)

L46_10 ==   \* line 46
  /\ pc = "L46_10"
  /\ pc' = ("done") /\ result' = FALSE /\ UNCHANGED <<fault, posts, k, n, m, i, bound_i, j, bound_j>>

L48_9 ==   \* line 48
  /\ pc = "L48_9"
  /\ IF ~(i + 1 <= UMax)
     THEN pc' = "fault" /\ fault' = "overflow, line 48" /\ UNCHANGED <<posts, k, result, n, m, i, bound_i, j, bound_j>>
     ELSE (pc' = ("L44_8") /\ i' = (i + 1) /\ UNCHANGED <<fault, posts, k, result, n, m, bound_i, j, bound_j>>)

L50_7 ==   \* line 50
  /\ pc = "L50_7"
  /\ pc' = (IF (m > 0) THEN "L51_6" ELSE "L59_1") /\ UNCHANGED <<fault, posts, k, result, n, m, i, bound_i, j, bound_j>>

L51_6 ==   \* line 51
  /\ pc = "L51_6"
  /\ pc' = ("L52_2") /\ j' = m /\ UNCHANGED <<fault, posts, k, result, n, m, i, bound_i, bound_j>>

L52_2 ==   \* line 52
  /\ pc = "L52_2"
  /\ pc' = (IF (j < n) THEN "L53_5" ELSE "L59_1") /\ bound_j' = (IF (j < n) THEN Monus(n, j) ELSE Undef) /\ UNCHANGED <<fault, posts, k, result, n, m, i, bound_i, j>>

L53_5 ==   \* line 53
  /\ pc = "L53_5"
  /\ IF ~(m >= 1)
     THEN pc' = "fault" /\ fault' = "subtraction below zero, line 53" /\ UNCHANGED <<posts, k, result, n, m, i, bound_i, j, bound_j>>
     ELSE IF ~((m - 1) < Len(posts))
        THEN pc' = "fault" /\ fault' = "index out of bounds, line 53" /\ UNCHANGED <<posts, k, result, n, m, i, bound_i, j, bound_j>>
        ELSE IF ~(j < Len(posts))
           THEN pc' = "fault" /\ fault' = "index out of bounds, line 53" /\ UNCHANGED <<posts, k, result, n, m, i, bound_i, j, bound_j>>
           ELSE IF ~(Cardinality({r_ \in BOOLEAN : ((r_ = TRUE) <=> Spec_Before(posts[(m - 1) + 1], posts[j + 1]))}) = 1)
              THEN pc' = "fault" /\ fault' = "before's contract does not fix its result, line 53" /\ UNCHANGED <<posts, k, result, n, m, i, bound_i, j, bound_j>>
              ELSE (pc' = (IF ~((CHOOSE r_ \in BOOLEAN : ((r_ = TRUE) <=> Spec_Before(posts[(m - 1) + 1], posts[j + 1])))) THEN "L54_4" ELSE "L56_3") /\ UNCHANGED <<fault, posts, k, result, n, m, i, bound_i, j, bound_j>>)

L54_4 ==   \* line 54
  /\ pc = "L54_4"
  /\ pc' = ("done") /\ result' = FALSE /\ UNCHANGED <<fault, posts, k, n, m, i, bound_i, j, bound_j>>

L56_3 ==   \* line 56
  /\ pc = "L56_3"
  /\ IF ~(j + 1 <= UMax)
     THEN pc' = "fault" /\ fault' = "overflow, line 56" /\ UNCHANGED <<posts, k, result, n, m, i, bound_i, j, bound_j>>
     ELSE (pc' = ("L52_2") /\ j' = (j + 1) /\ UNCHANGED <<fault, posts, k, result, n, m, i, bound_i, bound_j>>)

L59_1 ==   \* line 59
  /\ pc = "L59_1"
  /\ pc' = ("done") /\ result' = TRUE /\ UNCHANGED <<fault, posts, k, n, m, i, bound_i, j, bound_j>>

Next ==
  \/ L41_14
  \/ L42_13
  \/ L43_12
  \/ L44_8
  \/ L45_11
  \/ L46_10
  \/ L48_9
  \/ L50_7
  \/ L51_6
  \/ L52_2
  \/ L53_5
  \/ L54_4
  \/ L56_3
  \/ L59_1

Spec == Init /\ [][Next]_vars

NoFault == pc # "fault"
Ensures == pc = "done" => (((result = TRUE) <=> Spec_B(posts, k)))
Invariant_i == pc = "L44_8" => ((n = Len(posts)) /\ (Take(m, posts) = Take(k, posts)) /\ (m <= n) /\ (1 <= i) /\ Spec_Sorted(Take(i, posts)))
Measure_i == pc = "L44_8" /\ bound_i # Undef => Monus(m, i) < bound_i
Invariant_j == pc = "L52_2" => ((n = Len(posts)) /\ (Take(m, posts) = Take(k, posts)) /\ (0 < m) /\ (m <= j) /\ Spec_Sorted(Take(m, posts)) /\ Spec_Separated(Take(m, posts), Drop(m, Take(j, posts))))
Measure_j == pc = "L52_2" /\ bound_j # Undef => Monus(n, j) < bound_j
====
