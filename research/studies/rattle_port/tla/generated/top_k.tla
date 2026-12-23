---- MODULE top_k ----
(* Written by rattle2tla.py; do not edit. *)
EXTENDS RattlePrelude

VARIABLES pc, fault, keys, k, result, meets_b_keys, meets_b_k, n, m, i, j, top_k_prefix_keys, top_k_prefix_k, out, i_2, copy, x_iterator, x, out_2, i_3, test
vars == <<pc, fault, keys, k, result, meets_b_keys, meets_b_k, n, m, i, j, top_k_prefix_keys, top_k_prefix_k, out, i_2, copy, x_iterator, x, out_2, i_3, test>>

Spec_Sorted(l_) == Pairwise(LAMBDA a_, b_ : (a_ <= b_), l_)
Spec_Separated(p_, t_) == (\A a_ \in Nats : (Mem(a_, p_) => (\A b_ \in Nats : (Mem(b_, t_) => (a_ <= b_)))))
Spec_B(xs_, k_) == (Spec_Sorted(Take(k_, xs_)) /\ Spec_Separated(Take(k_, xs_), Drop(k_, xs_)))

Requires == TRUE

Init ==
  /\ pc = "L66_37"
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

L21_6 ==   \* line 21
  /\ pc = "L21_6"
  /\ pc' = ("L22_5") /\ out' = <<>> /\ UNCHANGED <<fault, keys, k, result, meets_b_keys, meets_b_k, n, m, i, j, top_k_prefix_keys, top_k_prefix_k, i_2, copy, x_iterator, x, out_2, i_3, test>>

L22_5 ==   \* line 22
  /\ pc = "L22_5"
  /\ pc' = ("L23_2") /\ i_2' = 0 /\ UNCHANGED <<fault, keys, k, result, meets_b_keys, meets_b_k, n, m, i, j, top_k_prefix_keys, top_k_prefix_k, out, copy, x_iterator, x, out_2, i_3, test>>

L23_2 ==   \* line 23
  /\ pc = "L23_2"
  /\ pc' = (IF ((i_2 < top_k_prefix_k) /\ (i_2 < Len(top_k_prefix_keys))) THEN "L24_4" ELSE "L27_1") /\ UNCHANGED <<fault, keys, k, result, meets_b_keys, meets_b_k, n, m, i, j, top_k_prefix_keys, top_k_prefix_k, out, i_2, copy, x_iterator, x, out_2, i_3, test>>

L24_4 ==   \* line 24
  /\ pc = "L24_4"
  /\ IF ~(i_2 < Len(top_k_prefix_keys))
     THEN pc' = "fault" /\ fault' = "index out of bounds, line 24" /\ UNCHANGED <<keys, k, result, meets_b_keys, meets_b_k, n, m, i, j, top_k_prefix_keys, top_k_prefix_k, out, i_2, copy, x_iterator, x, out_2, i_3, test>>
     ELSE (pc' = ("L25_3") /\ out' = Append(out, top_k_prefix_keys[i_2 + 1]) /\ UNCHANGED <<fault, keys, k, result, meets_b_keys, meets_b_k, n, m, i, j, top_k_prefix_keys, top_k_prefix_k, i_2, copy, x_iterator, x, out_2, i_3, test>>)

L25_3 ==   \* line 25
  /\ pc = "L25_3"
  /\ IF ~(i_2 + 1 <= UMax)
     THEN pc' = "fault" /\ fault' = "overflow, line 25" /\ UNCHANGED <<keys, k, result, meets_b_keys, meets_b_k, n, m, i, j, top_k_prefix_keys, top_k_prefix_k, out, i_2, copy, x_iterator, x, out_2, i_3, test>>
     ELSE (pc' = ("L23_2") /\ i_2' = (i_2 + 1) /\ UNCHANGED <<fault, keys, k, result, meets_b_keys, meets_b_k, n, m, i, j, top_k_prefix_keys, top_k_prefix_k, out, copy, x_iterator, x, out_2, i_3, test>>)

L27_1 ==   \* line 27
  /\ pc = "L27_1"
  /\ pc' = ("done") /\ result' = out /\ UNCHANGED <<fault, keys, k, meets_b_keys, meets_b_k, n, m, i, j, top_k_prefix_keys, top_k_prefix_k, out, i_2, copy, x_iterator, x, out_2, i_3, test>>

L36_35 ==   \* line 36
  /\ pc = "L36_35"
  /\ pc' = ("L37_34") /\ n' = Len(meets_b_keys) /\ UNCHANGED <<fault, keys, k, result, meets_b_keys, meets_b_k, m, i, j, top_k_prefix_keys, top_k_prefix_k, out, i_2, copy, x_iterator, x, out_2, i_3, test>>

L37_34 ==   \* line 37
  /\ pc = "L37_34"
  /\ pc' = ("L39_33") /\ m' = (IF (meets_b_k < n) THEN meets_b_k ELSE n) /\ UNCHANGED <<fault, keys, k, result, meets_b_keys, meets_b_k, n, i, j, top_k_prefix_keys, top_k_prefix_k, out, i_2, copy, x_iterator, x, out_2, i_3, test>>

L39_33 ==   \* line 39
  /\ pc = "L39_33"
  /\ pc' = ("L40_29") /\ i' = 1 /\ UNCHANGED <<fault, keys, k, result, meets_b_keys, meets_b_k, n, m, j, top_k_prefix_keys, top_k_prefix_k, out, i_2, copy, x_iterator, x, out_2, i_3, test>>

L40_29 ==   \* line 40
  /\ pc = "L40_29"
  /\ pc' = (IF (i < m) THEN "L41_32" ELSE "L47_28") /\ UNCHANGED <<fault, keys, k, result, meets_b_keys, meets_b_k, n, m, i, j, top_k_prefix_keys, top_k_prefix_k, out, i_2, copy, x_iterator, x, out_2, i_3, test>>

L41_32 ==   \* line 41
  /\ pc = "L41_32"
  /\ IF ~(i >= 1)
     THEN pc' = "fault" /\ fault' = "subtraction below zero, line 41" /\ UNCHANGED <<keys, k, result, meets_b_keys, meets_b_k, n, m, i, j, top_k_prefix_keys, top_k_prefix_k, out, i_2, copy, x_iterator, x, out_2, i_3, test>>
     ELSE IF ~((i - 1) < Len(meets_b_keys))
        THEN pc' = "fault" /\ fault' = "index out of bounds, line 41" /\ UNCHANGED <<keys, k, result, meets_b_keys, meets_b_k, n, m, i, j, top_k_prefix_keys, top_k_prefix_k, out, i_2, copy, x_iterator, x, out_2, i_3, test>>
        ELSE IF ~(i < Len(meets_b_keys))
           THEN pc' = "fault" /\ fault' = "index out of bounds, line 41" /\ UNCHANGED <<keys, k, result, meets_b_keys, meets_b_k, n, m, i, j, top_k_prefix_keys, top_k_prefix_k, out, i_2, copy, x_iterator, x, out_2, i_3, test>>
           ELSE (pc' = (IF (meets_b_keys[(i - 1) + 1] > meets_b_keys[i + 1]) THEN "L42_31" ELSE "L44_30") /\ UNCHANGED <<fault, keys, k, result, meets_b_keys, meets_b_k, n, m, i, j, top_k_prefix_keys, top_k_prefix_k, out, i_2, copy, x_iterator, x, out_2, i_3, test>>)

L42_31 ==   \* line 42
  /\ pc = "L42_31"
  /\ pc' = ("L66_21") /\ test' = FALSE /\ UNCHANGED <<fault, keys, k, result, meets_b_keys, meets_b_k, n, m, i, j, top_k_prefix_keys, top_k_prefix_k, out, i_2, copy, x_iterator, x, out_2, i_3>>

L44_30 ==   \* line 44
  /\ pc = "L44_30"
  /\ IF ~(i + 1 <= UMax)
     THEN pc' = "fault" /\ fault' = "overflow, line 44" /\ UNCHANGED <<keys, k, result, meets_b_keys, meets_b_k, n, m, i, j, top_k_prefix_keys, top_k_prefix_k, out, i_2, copy, x_iterator, x, out_2, i_3, test>>
     ELSE (pc' = ("L40_29") /\ i' = (i + 1) /\ UNCHANGED <<fault, keys, k, result, meets_b_keys, meets_b_k, n, m, j, top_k_prefix_keys, top_k_prefix_k, out, i_2, copy, x_iterator, x, out_2, i_3, test>>)

L47_28 ==   \* line 47
  /\ pc = "L47_28"
  /\ pc' = (IF (m > 0) THEN "L48_27" ELSE "L56_22") /\ UNCHANGED <<fault, keys, k, result, meets_b_keys, meets_b_k, n, m, i, j, top_k_prefix_keys, top_k_prefix_k, out, i_2, copy, x_iterator, x, out_2, i_3, test>>

L48_27 ==   \* line 48
  /\ pc = "L48_27"
  /\ pc' = ("L49_23") /\ j' = m /\ UNCHANGED <<fault, keys, k, result, meets_b_keys, meets_b_k, n, m, i, top_k_prefix_keys, top_k_prefix_k, out, i_2, copy, x_iterator, x, out_2, i_3, test>>

L49_23 ==   \* line 49
  /\ pc = "L49_23"
  /\ pc' = (IF (j < n) THEN "L50_26" ELSE "L56_22") /\ UNCHANGED <<fault, keys, k, result, meets_b_keys, meets_b_k, n, m, i, j, top_k_prefix_keys, top_k_prefix_k, out, i_2, copy, x_iterator, x, out_2, i_3, test>>

L50_26 ==   \* line 50
  /\ pc = "L50_26"
  /\ IF ~(m >= 1)
     THEN pc' = "fault" /\ fault' = "subtraction below zero, line 50" /\ UNCHANGED <<keys, k, result, meets_b_keys, meets_b_k, n, m, i, j, top_k_prefix_keys, top_k_prefix_k, out, i_2, copy, x_iterator, x, out_2, i_3, test>>
     ELSE IF ~((m - 1) < Len(meets_b_keys))
        THEN pc' = "fault" /\ fault' = "index out of bounds, line 50" /\ UNCHANGED <<keys, k, result, meets_b_keys, meets_b_k, n, m, i, j, top_k_prefix_keys, top_k_prefix_k, out, i_2, copy, x_iterator, x, out_2, i_3, test>>
        ELSE IF ~(j < Len(meets_b_keys))
           THEN pc' = "fault" /\ fault' = "index out of bounds, line 50" /\ UNCHANGED <<keys, k, result, meets_b_keys, meets_b_k, n, m, i, j, top_k_prefix_keys, top_k_prefix_k, out, i_2, copy, x_iterator, x, out_2, i_3, test>>
           ELSE (pc' = (IF (meets_b_keys[(m - 1) + 1] > meets_b_keys[j + 1]) THEN "L51_25" ELSE "L53_24") /\ UNCHANGED <<fault, keys, k, result, meets_b_keys, meets_b_k, n, m, i, j, top_k_prefix_keys, top_k_prefix_k, out, i_2, copy, x_iterator, x, out_2, i_3, test>>)

L51_25 ==   \* line 51
  /\ pc = "L51_25"
  /\ pc' = ("L66_21") /\ test' = FALSE /\ UNCHANGED <<fault, keys, k, result, meets_b_keys, meets_b_k, n, m, i, j, top_k_prefix_keys, top_k_prefix_k, out, i_2, copy, x_iterator, x, out_2, i_3>>

L53_24 ==   \* line 53
  /\ pc = "L53_24"
  /\ IF ~(j + 1 <= UMax)
     THEN pc' = "fault" /\ fault' = "overflow, line 53" /\ UNCHANGED <<keys, k, result, meets_b_keys, meets_b_k, n, m, i, j, top_k_prefix_keys, top_k_prefix_k, out, i_2, copy, x_iterator, x, out_2, i_3, test>>
     ELSE (pc' = ("L49_23") /\ j' = (j + 1) /\ UNCHANGED <<fault, keys, k, result, meets_b_keys, meets_b_k, n, m, i, top_k_prefix_keys, top_k_prefix_k, out, i_2, copy, x_iterator, x, out_2, i_3, test>>)

L56_22 ==   \* line 56
  /\ pc = "L56_22"
  /\ pc' = ("L66_21") /\ test' = TRUE /\ UNCHANGED <<fault, keys, k, result, meets_b_keys, meets_b_k, n, m, i, j, top_k_prefix_keys, top_k_prefix_k, out, i_2, copy, x_iterator, x, out_2, i_3>>

L66_21 ==   \* line 66
  /\ pc = "L66_21"
  /\ pc' = (IF test THEN "L67_8" ELSE "L69_20") /\ UNCHANGED <<fault, keys, k, result, meets_b_keys, meets_b_k, n, m, i, j, top_k_prefix_keys, top_k_prefix_k, out, i_2, copy, x_iterator, x, out_2, i_3, test>>

L66_36 ==   \* line 66
  /\ pc = "L66_36"
  /\ pc' = ("L36_35") /\ UNCHANGED <<fault, keys, k, result, meets_b_keys, meets_b_k, n, m, i, j, top_k_prefix_keys, top_k_prefix_k, out, i_2, copy, x_iterator, x, out_2, i_3, test>>

L66_37 ==   \* line 66
  /\ pc = "L66_37"
  /\ pc' = ("L66_36") /\ meets_b_keys' = keys /\ meets_b_k' = k /\ UNCHANGED <<fault, keys, k, result, n, m, i, j, top_k_prefix_keys, top_k_prefix_k, out, i_2, copy, x_iterator, x, out_2, i_3, test>>

L67_7 ==   \* line 67
  /\ pc = "L67_7"
  /\ IF ~(Spec_B(top_k_prefix_keys, top_k_prefix_k))
     THEN pc' = "fault" /\ fault' = "top_k_prefix called without its requires, line 67" /\ UNCHANGED <<keys, k, result, meets_b_keys, meets_b_k, n, m, i, j, top_k_prefix_keys, top_k_prefix_k, out, i_2, copy, x_iterator, x, out_2, i_3, test>>
     ELSE (pc' = ("L21_6") /\ UNCHANGED <<fault, keys, k, result, meets_b_keys, meets_b_k, n, m, i, j, top_k_prefix_keys, top_k_prefix_k, out, i_2, copy, x_iterator, x, out_2, i_3, test>>)

L67_8 ==   \* line 67
  /\ pc = "L67_8"
  /\ pc' = ("L67_7") /\ top_k_prefix_keys' = keys /\ top_k_prefix_k' = k /\ UNCHANGED <<fault, keys, k, result, meets_b_keys, meets_b_k, n, m, i, j, out, i_2, copy, x_iterator, x, out_2, i_3, test>>

L69_20 ==   \* line 69
  /\ pc = "L69_20"
  /\ pc' = ("L70_19") /\ copy' = <<>> /\ UNCHANGED <<fault, keys, k, result, meets_b_keys, meets_b_k, n, m, i, j, top_k_prefix_keys, top_k_prefix_k, out, i_2, x_iterator, x, out_2, i_3, test>>

L70_16 ==   \* line 70
  /\ pc = "L70_16"
  /\ pc' = (IF x_iterator # <<>> THEN "L70_18" ELSE "L73_15") /\ UNCHANGED <<fault, keys, k, result, meets_b_keys, meets_b_k, n, m, i, j, top_k_prefix_keys, top_k_prefix_k, out, i_2, copy, x_iterator, x, out_2, i_3, test>>

L70_18 ==   \* line 70
  /\ pc = "L70_18"
  /\ pc' = ("L71_17") /\ x' = Head(x_iterator) /\ x_iterator' = Tail(x_iterator) /\ UNCHANGED <<fault, keys, k, result, meets_b_keys, meets_b_k, n, m, i, j, top_k_prefix_keys, top_k_prefix_k, out, i_2, copy, out_2, i_3, test>>

L70_19 ==   \* line 70
  /\ pc = "L70_19"
  /\ pc' = ("L70_16") /\ x_iterator' = keys /\ UNCHANGED <<fault, keys, k, result, meets_b_keys, meets_b_k, n, m, i, j, top_k_prefix_keys, top_k_prefix_k, out, i_2, copy, x, out_2, i_3, test>>

L71_17 ==   \* line 71
  /\ pc = "L71_17"
  /\ pc' = ("L70_16") /\ copy' = Append(copy, x) /\ UNCHANGED <<fault, keys, k, result, meets_b_keys, meets_b_k, n, m, i, j, top_k_prefix_keys, top_k_prefix_k, out, i_2, x_iterator, x, out_2, i_3, test>>

L73_15 ==   \* line 73
  /\ pc = "L73_15"
  /\ pc' = ("L74_14") /\ copy' \in SortedPerms(copy) /\ UNCHANGED <<fault, keys, k, result, meets_b_keys, meets_b_k, n, m, i, j, top_k_prefix_keys, top_k_prefix_k, out, i_2, x_iterator, x, out_2, i_3, test>>

L74_14 ==   \* line 74
  /\ pc = "L74_14"
  /\ pc' = ("L75_13") /\ out_2' = <<>> /\ UNCHANGED <<fault, keys, k, result, meets_b_keys, meets_b_k, n, m, i, j, top_k_prefix_keys, top_k_prefix_k, out, i_2, copy, x_iterator, x, i_3, test>>

L75_13 ==   \* line 75
  /\ pc = "L75_13"
  /\ pc' = ("L76_10") /\ i_3' = 0 /\ UNCHANGED <<fault, keys, k, result, meets_b_keys, meets_b_k, n, m, i, j, top_k_prefix_keys, top_k_prefix_k, out, i_2, copy, x_iterator, x, out_2, test>>

L76_10 ==   \* line 76
  /\ pc = "L76_10"
  /\ pc' = (IF ((i_3 < k) /\ (i_3 < Len(copy))) THEN "L77_12" ELSE "L80_9") /\ UNCHANGED <<fault, keys, k, result, meets_b_keys, meets_b_k, n, m, i, j, top_k_prefix_keys, top_k_prefix_k, out, i_2, copy, x_iterator, x, out_2, i_3, test>>

L77_12 ==   \* line 77
  /\ pc = "L77_12"
  /\ IF ~(i_3 < Len(copy))
     THEN pc' = "fault" /\ fault' = "index out of bounds, line 77" /\ UNCHANGED <<keys, k, result, meets_b_keys, meets_b_k, n, m, i, j, top_k_prefix_keys, top_k_prefix_k, out, i_2, copy, x_iterator, x, out_2, i_3, test>>
     ELSE (pc' = ("L78_11") /\ out_2' = Append(out_2, copy[i_3 + 1]) /\ UNCHANGED <<fault, keys, k, result, meets_b_keys, meets_b_k, n, m, i, j, top_k_prefix_keys, top_k_prefix_k, out, i_2, copy, x_iterator, x, i_3, test>>)

L78_11 ==   \* line 78
  /\ pc = "L78_11"
  /\ IF ~(i_3 + 1 <= UMax)
     THEN pc' = "fault" /\ fault' = "overflow, line 78" /\ UNCHANGED <<keys, k, result, meets_b_keys, meets_b_k, n, m, i, j, top_k_prefix_keys, top_k_prefix_k, out, i_2, copy, x_iterator, x, out_2, i_3, test>>
     ELSE (pc' = ("L76_10") /\ i_3' = (i_3 + 1) /\ UNCHANGED <<fault, keys, k, result, meets_b_keys, meets_b_k, n, m, i, j, top_k_prefix_keys, top_k_prefix_k, out, i_2, copy, x_iterator, x, out_2, test>>)

L80_9 ==   \* line 80
  /\ pc = "L80_9"
  /\ pc' = ("done") /\ result' = out_2 /\ UNCHANGED <<fault, keys, k, meets_b_keys, meets_b_k, n, m, i, j, top_k_prefix_keys, top_k_prefix_k, out, i_2, copy, x_iterator, x, out_2, i_3, test>>

Next ==
  \/ L21_6
  \/ L22_5
  \/ L23_2
  \/ L24_4
  \/ L25_3
  \/ L27_1
  \/ L36_35
  \/ L37_34
  \/ L39_33
  \/ L40_29
  \/ L41_32
  \/ L42_31
  \/ L44_30
  \/ L47_28
  \/ L48_27
  \/ L49_23
  \/ L50_26
  \/ L51_25
  \/ L53_24
  \/ L56_22
  \/ L66_21
  \/ L66_36
  \/ L66_37
  \/ L67_7
  \/ L67_8
  \/ L69_20
  \/ L70_16
  \/ L70_18
  \/ L70_19
  \/ L71_17
  \/ L73_15
  \/ L74_14
  \/ L75_13
  \/ L76_10
  \/ L77_12
  \/ L78_11
  \/ L80_9

Spec == Init /\ [][Next]_vars /\ WF_vars(Next)

NoFault == pc # "fault"
Ensures == pc = "done" => ((\A s_ \in Lists : (Perm(keys, s_) => (Spec_Sorted(s_) => (result = Take(k, s_))))))
Terminates == <>(pc = "done")
====
