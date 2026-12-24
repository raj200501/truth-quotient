---- MODULE top_k_inductive ----
(* Written by rattle2tla.py; do not edit. *)
EXTENDS RattlePrelude

VARIABLES pc, fault, keys, k, result, meets_b_keys, meets_b_k, top_k_prefix_keys, top_k_prefix_k, copy, x_iterator, x, out, i, bound_i, test
vars == <<pc, fault, keys, k, result, meets_b_keys, meets_b_k, top_k_prefix_keys, top_k_prefix_k, copy, x_iterator, x, out, i, bound_i, test>>

Spec_Sorted(l_) == Pairwise(LAMBDA a_, b_ : (a_ <= b_), l_)
Spec_Separated(p_, t_) == (\A a_ \in Nats : (Mem(a_, p_) => (\A b_ \in Nats : (Mem(b_, t_) => (a_ <= b_)))))
Spec_B(xs_, k_) == (Spec_Sorted(Take(k_, xs_)) /\ Spec_Separated(Take(k_, xs_), Drop(k_, xs_)))
Spec_Top(xs_, k_, out_) == (\E rest_ \in Lists : (Perm(xs_, (out_ \o rest_)) /\ Spec_Sorted(out_) /\ Spec_Separated(out_, rest_) /\ (Len(out_) = Min(k_, Len(xs_)))))

Entry ==
  /\ pc = "L68_17"
  /\ fault = "none"
  /\ keys \in Lists
  /\ k \in Nats
  /\ result = Undef
  /\ meets_b_keys = Undef
  /\ meets_b_k = Undef
  /\ top_k_prefix_keys = Undef
  /\ top_k_prefix_k = Undef
  /\ copy = Undef
  /\ x_iterator = Undef
  /\ x = Undef
  /\ out = Undef
  /\ i = Undef
  /\ bound_i = Undef
  /\ test = Undef

Head_x ==
  /\ pc = "L72_10"
  /\ fault = "none"
  /\ keys \in Lists
  /\ copy \in Lists
  /\ x_iterator \in Lists
  /\ ((copy \o x_iterator) = keys)
  /\ k \in Nats
  /\ result = Undef
  /\ meets_b_keys = Undef
  /\ meets_b_k = Undef
  /\ top_k_prefix_keys = Undef
  /\ top_k_prefix_k = Undef
  /\ x = Undef
  /\ out = Undef
  /\ i = Undef
  /\ bound_i = Undef
  /\ test = Undef

Head_i ==
  /\ pc = "L78_4"
  /\ fault = "none"
  /\ keys \in Lists
  /\ copy \in Lists
  /\ Perm(keys, copy)
  /\ Spec_Sorted(copy)
  /\ out \in Lists
  /\ k \in Nats
  /\ i \in Nats
  /\ (i <= k)
  /\ (out = Take(i, copy))
  /\ result = Undef
  /\ meets_b_keys = Undef
  /\ meets_b_k = Undef
  /\ top_k_prefix_keys = Undef
  /\ top_k_prefix_k = Undef
  /\ x_iterator = Undef
  /\ x = Undef
  /\ bound_i = Undef
  /\ test = Undef

Init == Entry \/ Head_x \/ Head_i

L68_15 ==   \* line 68
  /\ pc = "L68_15"
  /\ pc' = (IF test THEN "L69_2" ELSE "L71_14") /\ UNCHANGED <<fault, keys, k, result, meets_b_keys, meets_b_k, top_k_prefix_keys, top_k_prefix_k, copy, x_iterator, x, out, i, bound_i, test>>

L68_16 ==   \* line 68
  /\ pc = "L68_16"
  /\ IF ~({r_ \in BOOLEAN : ((r_ = TRUE) <=> Spec_B(meets_b_keys, meets_b_k))} # {})
     THEN pc' = "fault" /\ fault' = "no result in the bounds meets meets_b's ensures, line 68" /\ UNCHANGED <<keys, k, result, meets_b_keys, meets_b_k, top_k_prefix_keys, top_k_prefix_k, copy, x_iterator, x, out, i, bound_i, test>>
     ELSE (pc' = ("L68_15") /\ test' \in {r_ \in BOOLEAN : ((r_ = TRUE) <=> Spec_B(meets_b_keys, meets_b_k))} /\ UNCHANGED <<fault, keys, k, result, meets_b_keys, meets_b_k, top_k_prefix_keys, top_k_prefix_k, copy, x_iterator, x, out, i, bound_i>>)

L68_17 ==   \* line 68
  /\ pc = "L68_17"
  /\ pc' = ("L68_16") /\ meets_b_keys' = keys /\ meets_b_k' = k /\ UNCHANGED <<fault, keys, k, result, top_k_prefix_keys, top_k_prefix_k, copy, x_iterator, x, out, i, bound_i, test>>

L69_1 ==   \* line 69
  /\ pc = "L69_1"
  /\ IF ~(Spec_B(top_k_prefix_keys, top_k_prefix_k))
     THEN pc' = "fault" /\ fault' = "top_k_prefix called without its requires, line 69" /\ UNCHANGED <<keys, k, result, meets_b_keys, meets_b_k, top_k_prefix_keys, top_k_prefix_k, copy, x_iterator, x, out, i, bound_i, test>>
     ELSE IF ~({r_ \in Lists : (\A s_ \in Lists : (Perm(top_k_prefix_keys, s_) => (Spec_Sorted(s_) => (r_ = Take(top_k_prefix_k, s_))))) /\ Spec_Top(top_k_prefix_keys, top_k_prefix_k, r_)} # {})
        THEN pc' = "fault" /\ fault' = "no result in the bounds meets top_k_prefix's ensures, line 69" /\ UNCHANGED <<keys, k, result, meets_b_keys, meets_b_k, top_k_prefix_keys, top_k_prefix_k, copy, x_iterator, x, out, i, bound_i, test>>
        ELSE (pc' = ("done") /\ result' \in {r_ \in Lists : (\A s_ \in Lists : (Perm(top_k_prefix_keys, s_) => (Spec_Sorted(s_) => (r_ = Take(top_k_prefix_k, s_))))) /\ Spec_Top(top_k_prefix_keys, top_k_prefix_k, r_)} /\ UNCHANGED <<fault, keys, k, meets_b_keys, meets_b_k, top_k_prefix_keys, top_k_prefix_k, copy, x_iterator, x, out, i, bound_i, test>>)

L69_2 ==   \* line 69
  /\ pc = "L69_2"
  /\ pc' = ("L69_1") /\ top_k_prefix_keys' = keys /\ top_k_prefix_k' = k /\ UNCHANGED <<fault, keys, k, result, meets_b_keys, meets_b_k, copy, x_iterator, x, out, i, bound_i, test>>

L71_14 ==   \* line 71
  /\ pc = "L71_14"
  /\ pc' = ("L72_13") /\ copy' = <<>> /\ UNCHANGED <<fault, keys, k, result, meets_b_keys, meets_b_k, top_k_prefix_keys, top_k_prefix_k, x_iterator, x, out, i, bound_i, test>>

L72_10 ==   \* line 72
  /\ pc = "L72_10"
  /\ pc' = (IF x_iterator # <<>> THEN "L72_12" ELSE "L75_9") /\ UNCHANGED <<fault, keys, k, result, meets_b_keys, meets_b_k, top_k_prefix_keys, top_k_prefix_k, copy, x_iterator, x, out, i, bound_i, test>>

L72_12 ==   \* line 72
  /\ pc = "L72_12"
  /\ pc' = ("L73_11") /\ x' = Head(x_iterator) /\ x_iterator' = Tail(x_iterator) /\ UNCHANGED <<fault, keys, k, result, meets_b_keys, meets_b_k, top_k_prefix_keys, top_k_prefix_k, copy, out, i, bound_i, test>>

L72_13 ==   \* line 72
  /\ pc = "L72_13"
  /\ pc' = ("L72_10") /\ x_iterator' = keys /\ UNCHANGED <<fault, keys, k, result, meets_b_keys, meets_b_k, top_k_prefix_keys, top_k_prefix_k, copy, x, out, i, bound_i, test>>

L73_11 ==   \* line 73
  /\ pc = "L73_11"
  /\ pc' = ("L72_10") /\ copy' = Append(copy, x) /\ UNCHANGED <<fault, keys, k, result, meets_b_keys, meets_b_k, top_k_prefix_keys, top_k_prefix_k, x_iterator, x, out, i, bound_i, test>>

L75_9 ==   \* line 75
  /\ pc = "L75_9"
  /\ pc' = ("L76_8") /\ copy' \in SortedPerms(copy) /\ UNCHANGED <<fault, keys, k, result, meets_b_keys, meets_b_k, top_k_prefix_keys, top_k_prefix_k, x_iterator, x, out, i, bound_i, test>>

L76_8 ==   \* line 76
  /\ pc = "L76_8"
  /\ pc' = ("L77_7") /\ out' = <<>> /\ UNCHANGED <<fault, keys, k, result, meets_b_keys, meets_b_k, top_k_prefix_keys, top_k_prefix_k, copy, x_iterator, x, i, bound_i, test>>

L77_7 ==   \* line 77
  /\ pc = "L77_7"
  /\ pc' = ("L78_4") /\ i' = 0 /\ UNCHANGED <<fault, keys, k, result, meets_b_keys, meets_b_k, top_k_prefix_keys, top_k_prefix_k, copy, x_iterator, x, out, bound_i, test>>

L78_4 ==   \* line 78
  /\ pc = "L78_4"
  /\ pc' = (IF ((i < k) /\ (i < Len(copy))) THEN "L79_6" ELSE "L82_3") /\ bound_i' = (IF ((i < k) /\ (i < Len(copy))) THEN Monus(k, i) ELSE Undef) /\ UNCHANGED <<fault, keys, k, result, meets_b_keys, meets_b_k, top_k_prefix_keys, top_k_prefix_k, copy, x_iterator, x, out, i, test>>

L79_6 ==   \* line 79
  /\ pc = "L79_6"
  /\ IF ~(i < Len(copy))
     THEN pc' = "fault" /\ fault' = "index out of bounds, line 79" /\ UNCHANGED <<keys, k, result, meets_b_keys, meets_b_k, top_k_prefix_keys, top_k_prefix_k, copy, x_iterator, x, out, i, bound_i, test>>
     ELSE (pc' = ("L80_5") /\ out' = Append(out, copy[i + 1]) /\ UNCHANGED <<fault, keys, k, result, meets_b_keys, meets_b_k, top_k_prefix_keys, top_k_prefix_k, copy, x_iterator, x, i, bound_i, test>>)

L80_5 ==   \* line 80
  /\ pc = "L80_5"
  /\ IF ~(i + 1 <= UMax)
     THEN pc' = "fault" /\ fault' = "overflow, line 80" /\ UNCHANGED <<keys, k, result, meets_b_keys, meets_b_k, top_k_prefix_keys, top_k_prefix_k, copy, x_iterator, x, out, i, bound_i, test>>
     ELSE (pc' = ("L78_4") /\ i' = (i + 1) /\ UNCHANGED <<fault, keys, k, result, meets_b_keys, meets_b_k, top_k_prefix_keys, top_k_prefix_k, copy, x_iterator, x, out, bound_i, test>>)

L82_3 ==   \* line 82
  /\ pc = "L82_3"
  /\ pc' = ("done") /\ result' = out /\ UNCHANGED <<fault, keys, k, meets_b_keys, meets_b_k, top_k_prefix_keys, top_k_prefix_k, copy, x_iterator, x, out, i, bound_i, test>>

Next ==
  \/ L68_15
  \/ L68_16
  \/ L68_17
  \/ L69_1
  \/ L69_2
  \/ L71_14
  \/ L72_10
  \/ L72_12
  \/ L72_13
  \/ L73_11
  \/ L75_9
  \/ L76_8
  \/ L77_7
  \/ L78_4
  \/ L79_6
  \/ L80_5
  \/ L82_3

Spec == Init /\ [][Next]_vars

NoFault == pc # "fault"
Ensures == pc = "done" => ((\A s_ \in Lists : (Perm(keys, s_) => (Spec_Sorted(s_) => (result = Take(k, s_))))) /\ Spec_Top(keys, k, result))
Invariant_x == pc = "L72_10" => (((copy \o x_iterator) = keys))
Invariant_i == pc = "L78_4" => (Perm(keys, copy) /\ Spec_Sorted(copy) /\ (i <= k) /\ (out = Take(i, copy)))
Measure_i == pc = "L78_4" /\ bound_i # Undef => Monus(k, i) < bound_i
====
