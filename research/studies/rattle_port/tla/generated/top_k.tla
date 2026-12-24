---- MODULE top_k ----
(* Written by rattle2tla.py; do not edit. *)
EXTENDS RattlePrelude

VARIABLES pc, fault, keys, k, result, meets_b_keys, meets_b_k, n, m, i, j, top_k_prefix_keys, top_k_prefix_k, out, i_2, copy, x_iterator, x, out_2, i_3, test
vars == <<pc, fault, keys, k, result, meets_b_keys, meets_b_k, n, m, i, j, top_k_prefix_keys, top_k_prefix_k, out, i_2, copy, x_iterator, x, out_2, i_3, test>>

Spec_Sorted(l_) == Pairwise(LAMBDA a_, b_ : (a_ <= b_), l_)
Spec_Separated(p_, t_) == (\A a_ \in Nats : (Mem(a_, p_) => (\A b_ \in Nats : (Mem(b_, t_) => (a_ <= b_)))))
Spec_B(xs_, k_) == (Spec_Sorted(Take(k_, xs_)) /\ Spec_Separated(Take(k_, xs_), Drop(k_, xs_)))
Spec_Top(xs_, k_, out_) == (\E rest_ \in Lists : (Perm(xs_, (out_ \o rest_)) /\ Spec_Sorted(out_) /\ Spec_Separated(out_, rest_) /\ (Len(out_) = Min(k_, Len(xs_)))))

Requires == TRUE

Init ==
  /\ pc = "L68_37"
  /\ fault = "none"
  /\ keys \in Lists
  /\ k \in Nats
  /\ result = Undef
  /\ meets_b_keys = Undef
  /\ meets_b_k = Undef
  /\ n = Undef
  /\ m = Undef
  /\ i = Undef
  /\ j = Undef
  /\ top_k_prefix_keys = Undef
  /\ top_k_prefix_k = Undef
  /\ out = Undef
  /\ i_2 = Undef
  /\ copy = Undef
  /\ x_iterator = Undef
  /\ x = Undef
  /\ out_2 = Undef
  /\ i_3 = Undef
  /\ test = Undef
  /\ Requires

L22_6 ==   \* line 22
  /\ pc = "L22_6"
  /\ pc' = ("L23_5") /\ out' = <<>> /\ UNCHANGED <<fault, keys, k, result, meets_b_keys, meets_b_k, n, m, i, j, top_k_prefix_keys, top_k_prefix_k, i_2, copy, x_iterator, x, out_2, i_3, test>>

L23_5 ==   \* line 23
  /\ pc = "L23_5"
  /\ pc' = ("L24_2") /\ i_2' = 0 /\ UNCHANGED <<fault, keys, k, result, meets_b_keys, meets_b_k, n, m, i, j, top_k_prefix_keys, top_k_prefix_k, out, copy, x_iterator, x, out_2, i_3, test>>

L24_2 ==   \* line 24
  /\ pc = "L24_2"
  /\ pc' = (IF ((i_2 < top_k_prefix_k) /\ (i_2 < Len(top_k_prefix_keys))) THEN "L25_4" ELSE "L28_1") /\ UNCHANGED <<fault, keys, k, result, meets_b_keys, meets_b_k, n, m, i, j, top_k_prefix_keys, top_k_prefix_k, out, i_2, copy, x_iterator, x, out_2, i_3, test>>

L25_4 ==   \* line 25
  /\ pc = "L25_4"
  /\ IF ~(i_2 < Len(top_k_prefix_keys))
     THEN pc' = "fault" /\ fault' = "index out of bounds, line 25" /\ UNCHANGED <<keys, k, result, meets_b_keys, meets_b_k, n, m, i, j, top_k_prefix_keys, top_k_prefix_k, out, i_2, copy, x_iterator, x, out_2, i_3, test>>
     ELSE (pc' = ("L26_3") /\ out' = Append(out, top_k_prefix_keys[i_2 + 1]) /\ UNCHANGED <<fault, keys, k, result, meets_b_keys, meets_b_k, n, m, i, j, top_k_prefix_keys, top_k_prefix_k, i_2, copy, x_iterator, x, out_2, i_3, test>>)

L26_3 ==   \* line 26
  /\ pc = "L26_3"
  /\ IF ~(i_2 + 1 <= UMax)
     THEN pc' = "fault" /\ fault' = "overflow, line 26" /\ UNCHANGED <<keys, k, result, meets_b_keys, meets_b_k, n, m, i, j, top_k_prefix_keys, top_k_prefix_k, out, i_2, copy, x_iterator, x, out_2, i_3, test>>
     ELSE (pc' = ("L24_2") /\ i_2' = (i_2 + 1) /\ UNCHANGED <<fault, keys, k, result, meets_b_keys, meets_b_k, n, m, i, j, top_k_prefix_keys, top_k_prefix_k, out, copy, x_iterator, x, out_2, i_3, test>>)

L28_1 ==   \* line 28
  /\ pc = "L28_1"
  /\ pc' = ("done") /\ result' = out /\ UNCHANGED <<fault, keys, k, meets_b_keys, meets_b_k, n, m, i, j, top_k_prefix_keys, top_k_prefix_k, out, i_2, copy, x_iterator, x, out_2, i_3, test>>

L37_35 ==   \* line 37
  /\ pc = "L37_35"
  /\ pc' = ("L38_34") /\ n' = Len(meets_b_keys) /\ UNCHANGED <<fault, keys, k, result, meets_b_keys, meets_b_k, m, i, j, top_k_prefix_keys, top_k_prefix_k, out, i_2, copy, x_iterator, x, out_2, i_3, test>>

L38_34 ==   \* line 38
  /\ pc = "L38_34"
  /\ pc' = ("L40_33") /\ m' = (IF (meets_b_k < n) THEN meets_b_k ELSE n) /\ UNCHANGED <<fault, keys, k, result, meets_b_keys, meets_b_k, n, i, j, top_k_prefix_keys, top_k_prefix_k, out, i_2, copy, x_iterator, x, out_2, i_3, test>>

L40_33 ==   \* line 40
  /\ pc = "L40_33"
  /\ pc' = ("L41_29") /\ i' = 1 /\ UNCHANGED <<fault, keys, k, result, meets_b_keys, meets_b_k, n, m, j, top_k_prefix_keys, top_k_prefix_k, out, i_2, copy, x_iterator, x, out_2, i_3, test>>

L41_29 ==   \* line 41
  /\ pc = "L41_29"
  /\ pc' = (IF (i < m) THEN "L42_32" ELSE "L48_28") /\ UNCHANGED <<fault, keys, k, result, meets_b_keys, meets_b_k, n, m, i, j, top_k_prefix_keys, top_k_prefix_k, out, i_2, copy, x_iterator, x, out_2, i_3, test>>

L42_32 ==   \* line 42
  /\ pc = "L42_32"
  /\ IF ~(i >= 1)
     THEN pc' = "fault" /\ fault' = "subtraction below zero, line 42" /\ UNCHANGED <<keys, k, result, meets_b_keys, meets_b_k, n, m, i, j, top_k_prefix_keys, top_k_prefix_k, out, i_2, copy, x_iterator, x, out_2, i_3, test>>
     ELSE IF ~((i - 1) < Len(meets_b_keys))
        THEN pc' = "fault" /\ fault' = "index out of bounds, line 42" /\ UNCHANGED <<keys, k, result, meets_b_keys, meets_b_k, n, m, i, j, top_k_prefix_keys, top_k_prefix_k, out, i_2, copy, x_iterator, x, out_2, i_3, test>>
        ELSE IF ~(i < Len(meets_b_keys))
           THEN pc' = "fault" /\ fault' = "index out of bounds, line 42" /\ UNCHANGED <<keys, k, result, meets_b_keys, meets_b_k, n, m, i, j, top_k_prefix_keys, top_k_prefix_k, out, i_2, copy, x_iterator, x, out_2, i_3, test>>
           ELSE (pc' = (IF (meets_b_keys[(i - 1) + 1] > meets_b_keys[i + 1]) THEN "L43_31" ELSE "L45_30") /\ UNCHANGED <<fault, keys, k, result, meets_b_keys, meets_b_k, n, m, i, j, top_k_prefix_keys, top_k_prefix_k, out, i_2, copy, x_iterator, x, out_2, i_3, test>>)

L43_31 ==   \* line 43
  /\ pc = "L43_31"
  /\ pc' = ("L68_21") /\ test' = FALSE /\ UNCHANGED <<fault, keys, k, result, meets_b_keys, meets_b_k, n, m, i, j, top_k_prefix_keys, top_k_prefix_k, out, i_2, copy, x_iterator, x, out_2, i_3>>

L45_30 ==   \* line 45
  /\ pc = "L45_30"
  /\ IF ~(i + 1 <= UMax)
     THEN pc' = "fault" /\ fault' = "overflow, line 45" /\ UNCHANGED <<keys, k, result, meets_b_keys, meets_b_k, n, m, i, j, top_k_prefix_keys, top_k_prefix_k, out, i_2, copy, x_iterator, x, out_2, i_3, test>>
     ELSE (pc' = ("L41_29") /\ i' = (i + 1) /\ UNCHANGED <<fault, keys, k, result, meets_b_keys, meets_b_k, n, m, j, top_k_prefix_keys, top_k_prefix_k, out, i_2, copy, x_iterator, x, out_2, i_3, test>>)

L48_28 ==   \* line 48
  /\ pc = "L48_28"
  /\ pc' = (IF (m > 0) THEN "L49_27" ELSE "L57_22") /\ UNCHANGED <<fault, keys, k, result, meets_b_keys, meets_b_k, n, m, i, j, top_k_prefix_keys, top_k_prefix_k, out, i_2, copy, x_iterator, x, out_2, i_3, test>>

L49_27 ==   \* line 49
  /\ pc = "L49_27"
  /\ pc' = ("L50_23") /\ j' = m /\ UNCHANGED <<fault, keys, k, result, meets_b_keys, meets_b_k, n, m, i, top_k_prefix_keys, top_k_prefix_k, out, i_2, copy, x_iterator, x, out_2, i_3, test>>

L50_23 ==   \* line 50
  /\ pc = "L50_23"
  /\ pc' = (IF (j < n) THEN "L51_26" ELSE "L57_22") /\ UNCHANGED <<fault, keys, k, result, meets_b_keys, meets_b_k, n, m, i, j, top_k_prefix_keys, top_k_prefix_k, out, i_2, copy, x_iterator, x, out_2, i_3, test>>

L51_26 ==   \* line 51
  /\ pc = "L51_26"
  /\ IF ~(m >= 1)
     THEN pc' = "fault" /\ fault' = "subtraction below zero, line 51" /\ UNCHANGED <<keys, k, result, meets_b_keys, meets_b_k, n, m, i, j, top_k_prefix_keys, top_k_prefix_k, out, i_2, copy, x_iterator, x, out_2, i_3, test>>
     ELSE IF ~((m - 1) < Len(meets_b_keys))
        THEN pc' = "fault" /\ fault' = "index out of bounds, line 51" /\ UNCHANGED <<keys, k, result, meets_b_keys, meets_b_k, n, m, i, j, top_k_prefix_keys, top_k_prefix_k, out, i_2, copy, x_iterator, x, out_2, i_3, test>>
        ELSE IF ~(j < Len(meets_b_keys))
           THEN pc' = "fault" /\ fault' = "index out of bounds, line 51" /\ UNCHANGED <<keys, k, result, meets_b_keys, meets_b_k, n, m, i, j, top_k_prefix_keys, top_k_prefix_k, out, i_2, copy, x_iterator, x, out_2, i_3, test>>
           ELSE (pc' = (IF (meets_b_keys[(m - 1) + 1] > meets_b_keys[j + 1]) THEN "L52_25" ELSE "L54_24") /\ UNCHANGED <<fault, keys, k, result, meets_b_keys, meets_b_k, n, m, i, j, top_k_prefix_keys, top_k_prefix_k, out, i_2, copy, x_iterator, x, out_2, i_3, test>>)

L52_25 ==   \* line 52
  /\ pc = "L52_25"
  /\ pc' = ("L68_21") /\ test' = FALSE /\ UNCHANGED <<fault, keys, k, result, meets_b_keys, meets_b_k, n, m, i, j, top_k_prefix_keys, top_k_prefix_k, out, i_2, copy, x_iterator, x, out_2, i_3>>

L54_24 ==   \* line 54
  /\ pc = "L54_24"
  /\ IF ~(j + 1 <= UMax)
     THEN pc' = "fault" /\ fault' = "overflow, line 54" /\ UNCHANGED <<keys, k, result, meets_b_keys, meets_b_k, n, m, i, j, top_k_prefix_keys, top_k_prefix_k, out, i_2, copy, x_iterator, x, out_2, i_3, test>>
     ELSE (pc' = ("L50_23") /\ j' = (j + 1) /\ UNCHANGED <<fault, keys, k, result, meets_b_keys, meets_b_k, n, m, i, top_k_prefix_keys, top_k_prefix_k, out, i_2, copy, x_iterator, x, out_2, i_3, test>>)

L57_22 ==   \* line 57
  /\ pc = "L57_22"
  /\ pc' = ("L68_21") /\ test' = TRUE /\ UNCHANGED <<fault, keys, k, result, meets_b_keys, meets_b_k, n, m, i, j, top_k_prefix_keys, top_k_prefix_k, out, i_2, copy, x_iterator, x, out_2, i_3>>

L68_21 ==   \* line 68
  /\ pc = "L68_21"
  /\ pc' = (IF test THEN "L69_8" ELSE "L71_20") /\ UNCHANGED <<fault, keys, k, result, meets_b_keys, meets_b_k, n, m, i, j, top_k_prefix_keys, top_k_prefix_k, out, i_2, copy, x_iterator, x, out_2, i_3, test>>

L68_36 ==   \* line 68
  /\ pc = "L68_36"
  /\ pc' = ("L37_35") /\ UNCHANGED <<fault, keys, k, result, meets_b_keys, meets_b_k, n, m, i, j, top_k_prefix_keys, top_k_prefix_k, out, i_2, copy, x_iterator, x, out_2, i_3, test>>

L68_37 ==   \* line 68
  /\ pc = "L68_37"
  /\ pc' = ("L68_36") /\ meets_b_keys' = keys /\ meets_b_k' = k /\ UNCHANGED <<fault, keys, k, result, n, m, i, j, top_k_prefix_keys, top_k_prefix_k, out, i_2, copy, x_iterator, x, out_2, i_3, test>>

L69_7 ==   \* line 69
  /\ pc = "L69_7"
  /\ IF ~(Spec_B(top_k_prefix_keys, top_k_prefix_k))
     THEN pc' = "fault" /\ fault' = "top_k_prefix called without its requires, line 69" /\ UNCHANGED <<keys, k, result, meets_b_keys, meets_b_k, n, m, i, j, top_k_prefix_keys, top_k_prefix_k, out, i_2, copy, x_iterator, x, out_2, i_3, test>>
     ELSE (pc' = ("L22_6") /\ UNCHANGED <<fault, keys, k, result, meets_b_keys, meets_b_k, n, m, i, j, top_k_prefix_keys, top_k_prefix_k, out, i_2, copy, x_iterator, x, out_2, i_3, test>>)

L69_8 ==   \* line 69
  /\ pc = "L69_8"
  /\ pc' = ("L69_7") /\ top_k_prefix_keys' = keys /\ top_k_prefix_k' = k /\ UNCHANGED <<fault, keys, k, result, meets_b_keys, meets_b_k, n, m, i, j, out, i_2, copy, x_iterator, x, out_2, i_3, test>>

L71_20 ==   \* line 71
  /\ pc = "L71_20"
  /\ pc' = ("L72_19") /\ copy' = <<>> /\ UNCHANGED <<fault, keys, k, result, meets_b_keys, meets_b_k, n, m, i, j, top_k_prefix_keys, top_k_prefix_k, out, i_2, x_iterator, x, out_2, i_3, test>>

L72_16 ==   \* line 72
  /\ pc = "L72_16"
  /\ pc' = (IF x_iterator # <<>> THEN "L72_18" ELSE "L75_15") /\ UNCHANGED <<fault, keys, k, result, meets_b_keys, meets_b_k, n, m, i, j, top_k_prefix_keys, top_k_prefix_k, out, i_2, copy, x_iterator, x, out_2, i_3, test>>

L72_18 ==   \* line 72
  /\ pc = "L72_18"
  /\ pc' = ("L73_17") /\ x' = Head(x_iterator) /\ x_iterator' = Tail(x_iterator) /\ UNCHANGED <<fault, keys, k, result, meets_b_keys, meets_b_k, n, m, i, j, top_k_prefix_keys, top_k_prefix_k, out, i_2, copy, out_2, i_3, test>>

L72_19 ==   \* line 72
  /\ pc = "L72_19"
  /\ pc' = ("L72_16") /\ x_iterator' = keys /\ UNCHANGED <<fault, keys, k, result, meets_b_keys, meets_b_k, n, m, i, j, top_k_prefix_keys, top_k_prefix_k, out, i_2, copy, x, out_2, i_3, test>>

L73_17 ==   \* line 73
  /\ pc = "L73_17"
  /\ pc' = ("L72_16") /\ copy' = Append(copy, x) /\ UNCHANGED <<fault, keys, k, result, meets_b_keys, meets_b_k, n, m, i, j, top_k_prefix_keys, top_k_prefix_k, out, i_2, x_iterator, x, out_2, i_3, test>>

L75_15 ==   \* line 75
  /\ pc = "L75_15"
  /\ pc' = ("L76_14") /\ copy' \in SortedPerms(copy) /\ UNCHANGED <<fault, keys, k, result, meets_b_keys, meets_b_k, n, m, i, j, top_k_prefix_keys, top_k_prefix_k, out, i_2, x_iterator, x, out_2, i_3, test>>

L76_14 ==   \* line 76
  /\ pc = "L76_14"
  /\ pc' = ("L77_13") /\ out_2' = <<>> /\ UNCHANGED <<fault, keys, k, result, meets_b_keys, meets_b_k, n, m, i, j, top_k_prefix_keys, top_k_prefix_k, out, i_2, copy, x_iterator, x, i_3, test>>

L77_13 ==   \* line 77
  /\ pc = "L77_13"
  /\ pc' = ("L78_10") /\ i_3' = 0 /\ UNCHANGED <<fault, keys, k, result, meets_b_keys, meets_b_k, n, m, i, j, top_k_prefix_keys, top_k_prefix_k, out, i_2, copy, x_iterator, x, out_2, test>>

L78_10 ==   \* line 78
  /\ pc = "L78_10"
  /\ pc' = (IF ((i_3 < k) /\ (i_3 < Len(copy))) THEN "L79_12" ELSE "L82_9") /\ UNCHANGED <<fault, keys, k, result, meets_b_keys, meets_b_k, n, m, i, j, top_k_prefix_keys, top_k_prefix_k, out, i_2, copy, x_iterator, x, out_2, i_3, test>>

L79_12 ==   \* line 79
  /\ pc = "L79_12"
  /\ IF ~(i_3 < Len(copy))
     THEN pc' = "fault" /\ fault' = "index out of bounds, line 79" /\ UNCHANGED <<keys, k, result, meets_b_keys, meets_b_k, n, m, i, j, top_k_prefix_keys, top_k_prefix_k, out, i_2, copy, x_iterator, x, out_2, i_3, test>>
     ELSE (pc' = ("L80_11") /\ out_2' = Append(out_2, copy[i_3 + 1]) /\ UNCHANGED <<fault, keys, k, result, meets_b_keys, meets_b_k, n, m, i, j, top_k_prefix_keys, top_k_prefix_k, out, i_2, copy, x_iterator, x, i_3, test>>)

L80_11 ==   \* line 80
  /\ pc = "L80_11"
  /\ IF ~(i_3 + 1 <= UMax)
     THEN pc' = "fault" /\ fault' = "overflow, line 80" /\ UNCHANGED <<keys, k, result, meets_b_keys, meets_b_k, n, m, i, j, top_k_prefix_keys, top_k_prefix_k, out, i_2, copy, x_iterator, x, out_2, i_3, test>>
     ELSE (pc' = ("L78_10") /\ i_3' = (i_3 + 1) /\ UNCHANGED <<fault, keys, k, result, meets_b_keys, meets_b_k, n, m, i, j, top_k_prefix_keys, top_k_prefix_k, out, i_2, copy, x_iterator, x, out_2, test>>)

L82_9 ==   \* line 82
  /\ pc = "L82_9"
  /\ pc' = ("done") /\ result' = out_2 /\ UNCHANGED <<fault, keys, k, meets_b_keys, meets_b_k, n, m, i, j, top_k_prefix_keys, top_k_prefix_k, out, i_2, copy, x_iterator, x, out_2, i_3, test>>

Next ==
  \/ L22_6
  \/ L23_5
  \/ L24_2
  \/ L25_4
  \/ L26_3
  \/ L28_1
  \/ L37_35
  \/ L38_34
  \/ L40_33
  \/ L41_29
  \/ L42_32
  \/ L43_31
  \/ L45_30
  \/ L48_28
  \/ L49_27
  \/ L50_23
  \/ L51_26
  \/ L52_25
  \/ L54_24
  \/ L57_22
  \/ L68_21
  \/ L68_36
  \/ L68_37
  \/ L69_7
  \/ L69_8
  \/ L71_20
  \/ L72_16
  \/ L72_18
  \/ L72_19
  \/ L73_17
  \/ L75_15
  \/ L76_14
  \/ L77_13
  \/ L78_10
  \/ L79_12
  \/ L80_11
  \/ L82_9

Spec == Init /\ [][Next]_vars /\ WF_vars(Next)

NoFault == pc # "fault"
Ensures == pc = "done" => ((\A s_ \in Lists : (Perm(keys, s_) => (Spec_Sorted(s_) => (result = Take(k, s_))))) /\ Spec_Top(keys, k, result))
Terminates == <>(pc = "done")
====
