---- MODULE top_k ----
(* Written by rattle2tla.py; do not edit. *)
EXTENDS RattlePrelude

VARIABLES pc, fault, posts, k, result, meets_b_posts, meets_b_k, n, m, i, j, top_k_prefix_posts, top_k_prefix_k, out, i_2, copy, x_iterator, x, out_2, i_3, test
vars == <<pc, fault, posts, k, result, meets_b_posts, meets_b_k, n, m, i, j, top_k_prefix_posts, top_k_prefix_k, out, i_2, copy, x_iterator, x, out_2, i_3, test>>

Spec_Before(a_, b_) == ((b_[1] < a_[1]) \/ ((a_[1] = b_[1]) /\ (a_[2] <= b_[2])))
Spec_Sorted(l_) == Pairwise(Spec_Before, l_)
Spec_Separated(p_, t_) == (\A a_ \in Posts : (Mem(a_, p_) => (\A b_ \in Posts : (Mem(b_, t_) => Spec_Before(a_, b_)))))
Spec_B(xs_, k_) == (Spec_Sorted(Take(k_, xs_)) /\ Spec_Separated(Take(k_, xs_), Drop(k_, xs_)))
Spec_Top(xs_, k_, out_) == (\E rest_ \in PostLists : (Perm(xs_, (out_ \o rest_)) /\ Spec_Sorted(out_) /\ Spec_Separated(out_, rest_) /\ (Len(out_) = Min(k_, Len(xs_)))))
Spec_ahead(a_, b_) == (Less(b_[1], a_[1]) \/ (Same(a_[1], b_[1]) /\ Less(a_[2], b_[2])))
Spec_order(a_, b_) == ByTests(Spec_ahead(a_, b_), Spec_ahead(b_, a_))

Requires == TRUE

Init ==
  /\ pc = "L68_37"
  /\ fault = "none"
  /\ posts \in PostLists
  /\ k \in Nats
  /\ result = Undef
  /\ meets_b_posts = Undef
  /\ meets_b_k = Undef
  /\ n = Undef
  /\ m = Undef
  /\ i = Undef
  /\ j = Undef
  /\ top_k_prefix_posts = Undef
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

L27_6 ==   \* line 27
  /\ pc = "L27_6"
  /\ pc' = ("L28_5") /\ out' = <<>> /\ UNCHANGED <<fault, posts, k, result, meets_b_posts, meets_b_k, n, m, i, j, top_k_prefix_posts, top_k_prefix_k, i_2, copy, x_iterator, x, out_2, i_3, test>>

L28_5 ==   \* line 28
  /\ pc = "L28_5"
  /\ pc' = ("L29_2") /\ i_2' = 0 /\ UNCHANGED <<fault, posts, k, result, meets_b_posts, meets_b_k, n, m, i, j, top_k_prefix_posts, top_k_prefix_k, out, copy, x_iterator, x, out_2, i_3, test>>

L29_2 ==   \* line 29
  /\ pc = "L29_2"
  /\ pc' = (IF ((i_2 < top_k_prefix_k) /\ (i_2 < Len(top_k_prefix_posts))) THEN "L30_4" ELSE "L33_1") /\ UNCHANGED <<fault, posts, k, result, meets_b_posts, meets_b_k, n, m, i, j, top_k_prefix_posts, top_k_prefix_k, out, i_2, copy, x_iterator, x, out_2, i_3, test>>

L30_4 ==   \* line 30
  /\ pc = "L30_4"
  /\ IF ~(i_2 < Len(top_k_prefix_posts))
     THEN pc' = "fault" /\ fault' = "index out of bounds, line 30" /\ UNCHANGED <<posts, k, result, meets_b_posts, meets_b_k, n, m, i, j, top_k_prefix_posts, top_k_prefix_k, out, i_2, copy, x_iterator, x, out_2, i_3, test>>
     ELSE (pc' = ("L31_3") /\ out' = Append(out, top_k_prefix_posts[i_2 + 1]) /\ UNCHANGED <<fault, posts, k, result, meets_b_posts, meets_b_k, n, m, i, j, top_k_prefix_posts, top_k_prefix_k, i_2, copy, x_iterator, x, out_2, i_3, test>>)

L31_3 ==   \* line 31
  /\ pc = "L31_3"
  /\ IF ~(i_2 + 1 <= UMax)
     THEN pc' = "fault" /\ fault' = "overflow, line 31" /\ UNCHANGED <<posts, k, result, meets_b_posts, meets_b_k, n, m, i, j, top_k_prefix_posts, top_k_prefix_k, out, i_2, copy, x_iterator, x, out_2, i_3, test>>
     ELSE (pc' = ("L29_2") /\ i_2' = (i_2 + 1) /\ UNCHANGED <<fault, posts, k, result, meets_b_posts, meets_b_k, n, m, i, j, top_k_prefix_posts, top_k_prefix_k, out, copy, x_iterator, x, out_2, i_3, test>>)

L33_1 ==   \* line 33
  /\ pc = "L33_1"
  /\ pc' = ("done") /\ result' = out /\ UNCHANGED <<fault, posts, k, meets_b_posts, meets_b_k, n, m, i, j, top_k_prefix_posts, top_k_prefix_k, out, i_2, copy, x_iterator, x, out_2, i_3, test>>

L41_35 ==   \* line 41
  /\ pc = "L41_35"
  /\ pc' = ("L42_34") /\ n' = Len(meets_b_posts) /\ UNCHANGED <<fault, posts, k, result, meets_b_posts, meets_b_k, m, i, j, top_k_prefix_posts, top_k_prefix_k, out, i_2, copy, x_iterator, x, out_2, i_3, test>>

L42_34 ==   \* line 42
  /\ pc = "L42_34"
  /\ pc' = ("L43_33") /\ m' = (IF (meets_b_k < n) THEN meets_b_k ELSE n) /\ UNCHANGED <<fault, posts, k, result, meets_b_posts, meets_b_k, n, i, j, top_k_prefix_posts, top_k_prefix_k, out, i_2, copy, x_iterator, x, out_2, i_3, test>>

L43_33 ==   \* line 43
  /\ pc = "L43_33"
  /\ pc' = ("L44_29") /\ i' = 1 /\ UNCHANGED <<fault, posts, k, result, meets_b_posts, meets_b_k, n, m, j, top_k_prefix_posts, top_k_prefix_k, out, i_2, copy, x_iterator, x, out_2, i_3, test>>

L44_29 ==   \* line 44
  /\ pc = "L44_29"
  /\ pc' = (IF (i < m) THEN "L45_32" ELSE "L50_28") /\ UNCHANGED <<fault, posts, k, result, meets_b_posts, meets_b_k, n, m, i, j, top_k_prefix_posts, top_k_prefix_k, out, i_2, copy, x_iterator, x, out_2, i_3, test>>

L45_32 ==   \* line 45
  /\ pc = "L45_32"
  /\ IF ~(i >= 1)
     THEN pc' = "fault" /\ fault' = "subtraction below zero, line 45" /\ UNCHANGED <<posts, k, result, meets_b_posts, meets_b_k, n, m, i, j, top_k_prefix_posts, top_k_prefix_k, out, i_2, copy, x_iterator, x, out_2, i_3, test>>
     ELSE IF ~((i - 1) < Len(meets_b_posts))
        THEN pc' = "fault" /\ fault' = "index out of bounds, line 45" /\ UNCHANGED <<posts, k, result, meets_b_posts, meets_b_k, n, m, i, j, top_k_prefix_posts, top_k_prefix_k, out, i_2, copy, x_iterator, x, out_2, i_3, test>>
        ELSE IF ~(i < Len(meets_b_posts))
           THEN pc' = "fault" /\ fault' = "index out of bounds, line 45" /\ UNCHANGED <<posts, k, result, meets_b_posts, meets_b_k, n, m, i, j, top_k_prefix_posts, top_k_prefix_k, out, i_2, copy, x_iterator, x, out_2, i_3, test>>
           ELSE (pc' = (IF ~(((meets_b_posts[(i - 1) + 1][1] > meets_b_posts[i + 1][1]) \/ ((meets_b_posts[(i - 1) + 1][1] = meets_b_posts[i + 1][1]) /\ (meets_b_posts[(i - 1) + 1][2] <= meets_b_posts[i + 1][2])))) THEN "L46_31" ELSE "L48_30") /\ UNCHANGED <<fault, posts, k, result, meets_b_posts, meets_b_k, n, m, i, j, top_k_prefix_posts, top_k_prefix_k, out, i_2, copy, x_iterator, x, out_2, i_3, test>>)

L46_31 ==   \* line 46
  /\ pc = "L46_31"
  /\ pc' = ("L68_21") /\ test' = FALSE /\ UNCHANGED <<fault, posts, k, result, meets_b_posts, meets_b_k, n, m, i, j, top_k_prefix_posts, top_k_prefix_k, out, i_2, copy, x_iterator, x, out_2, i_3>>

L48_30 ==   \* line 48
  /\ pc = "L48_30"
  /\ IF ~(i + 1 <= UMax)
     THEN pc' = "fault" /\ fault' = "overflow, line 48" /\ UNCHANGED <<posts, k, result, meets_b_posts, meets_b_k, n, m, i, j, top_k_prefix_posts, top_k_prefix_k, out, i_2, copy, x_iterator, x, out_2, i_3, test>>
     ELSE (pc' = ("L44_29") /\ i' = (i + 1) /\ UNCHANGED <<fault, posts, k, result, meets_b_posts, meets_b_k, n, m, j, top_k_prefix_posts, top_k_prefix_k, out, i_2, copy, x_iterator, x, out_2, i_3, test>>)

L50_28 ==   \* line 50
  /\ pc = "L50_28"
  /\ pc' = (IF (m > 0) THEN "L51_27" ELSE "L59_22") /\ UNCHANGED <<fault, posts, k, result, meets_b_posts, meets_b_k, n, m, i, j, top_k_prefix_posts, top_k_prefix_k, out, i_2, copy, x_iterator, x, out_2, i_3, test>>

L51_27 ==   \* line 51
  /\ pc = "L51_27"
  /\ pc' = ("L52_23") /\ j' = m /\ UNCHANGED <<fault, posts, k, result, meets_b_posts, meets_b_k, n, m, i, top_k_prefix_posts, top_k_prefix_k, out, i_2, copy, x_iterator, x, out_2, i_3, test>>

L52_23 ==   \* line 52
  /\ pc = "L52_23"
  /\ pc' = (IF (j < n) THEN "L53_26" ELSE "L59_22") /\ UNCHANGED <<fault, posts, k, result, meets_b_posts, meets_b_k, n, m, i, j, top_k_prefix_posts, top_k_prefix_k, out, i_2, copy, x_iterator, x, out_2, i_3, test>>

L53_26 ==   \* line 53
  /\ pc = "L53_26"
  /\ IF ~(m >= 1)
     THEN pc' = "fault" /\ fault' = "subtraction below zero, line 53" /\ UNCHANGED <<posts, k, result, meets_b_posts, meets_b_k, n, m, i, j, top_k_prefix_posts, top_k_prefix_k, out, i_2, copy, x_iterator, x, out_2, i_3, test>>
     ELSE IF ~((m - 1) < Len(meets_b_posts))
        THEN pc' = "fault" /\ fault' = "index out of bounds, line 53" /\ UNCHANGED <<posts, k, result, meets_b_posts, meets_b_k, n, m, i, j, top_k_prefix_posts, top_k_prefix_k, out, i_2, copy, x_iterator, x, out_2, i_3, test>>
        ELSE IF ~(j < Len(meets_b_posts))
           THEN pc' = "fault" /\ fault' = "index out of bounds, line 53" /\ UNCHANGED <<posts, k, result, meets_b_posts, meets_b_k, n, m, i, j, top_k_prefix_posts, top_k_prefix_k, out, i_2, copy, x_iterator, x, out_2, i_3, test>>
           ELSE (pc' = (IF ~(((meets_b_posts[(m - 1) + 1][1] > meets_b_posts[j + 1][1]) \/ ((meets_b_posts[(m - 1) + 1][1] = meets_b_posts[j + 1][1]) /\ (meets_b_posts[(m - 1) + 1][2] <= meets_b_posts[j + 1][2])))) THEN "L54_25" ELSE "L56_24") /\ UNCHANGED <<fault, posts, k, result, meets_b_posts, meets_b_k, n, m, i, j, top_k_prefix_posts, top_k_prefix_k, out, i_2, copy, x_iterator, x, out_2, i_3, test>>)

L54_25 ==   \* line 54
  /\ pc = "L54_25"
  /\ pc' = ("L68_21") /\ test' = FALSE /\ UNCHANGED <<fault, posts, k, result, meets_b_posts, meets_b_k, n, m, i, j, top_k_prefix_posts, top_k_prefix_k, out, i_2, copy, x_iterator, x, out_2, i_3>>

L56_24 ==   \* line 56
  /\ pc = "L56_24"
  /\ IF ~(j + 1 <= UMax)
     THEN pc' = "fault" /\ fault' = "overflow, line 56" /\ UNCHANGED <<posts, k, result, meets_b_posts, meets_b_k, n, m, i, j, top_k_prefix_posts, top_k_prefix_k, out, i_2, copy, x_iterator, x, out_2, i_3, test>>
     ELSE (pc' = ("L52_23") /\ j' = (j + 1) /\ UNCHANGED <<fault, posts, k, result, meets_b_posts, meets_b_k, n, m, i, top_k_prefix_posts, top_k_prefix_k, out, i_2, copy, x_iterator, x, out_2, i_3, test>>)

L59_22 ==   \* line 59
  /\ pc = "L59_22"
  /\ pc' = ("L68_21") /\ test' = TRUE /\ UNCHANGED <<fault, posts, k, result, meets_b_posts, meets_b_k, n, m, i, j, top_k_prefix_posts, top_k_prefix_k, out, i_2, copy, x_iterator, x, out_2, i_3>>

L68_21 ==   \* line 68
  /\ pc = "L68_21"
  /\ pc' = (IF test THEN "L69_8" ELSE "L71_20") /\ UNCHANGED <<fault, posts, k, result, meets_b_posts, meets_b_k, n, m, i, j, top_k_prefix_posts, top_k_prefix_k, out, i_2, copy, x_iterator, x, out_2, i_3, test>>

L68_36 ==   \* line 68
  /\ pc = "L68_36"
  /\ pc' = ("L41_35") /\ UNCHANGED <<fault, posts, k, result, meets_b_posts, meets_b_k, n, m, i, j, top_k_prefix_posts, top_k_prefix_k, out, i_2, copy, x_iterator, x, out_2, i_3, test>>

L68_37 ==   \* line 68
  /\ pc = "L68_37"
  /\ pc' = ("L68_36") /\ meets_b_posts' = posts /\ meets_b_k' = k /\ UNCHANGED <<fault, posts, k, result, n, m, i, j, top_k_prefix_posts, top_k_prefix_k, out, i_2, copy, x_iterator, x, out_2, i_3, test>>

L69_7 ==   \* line 69
  /\ pc = "L69_7"
  /\ IF ~(Spec_B(top_k_prefix_posts, top_k_prefix_k))
     THEN pc' = "fault" /\ fault' = "top_k_prefix called without its requires, line 69" /\ UNCHANGED <<posts, k, result, meets_b_posts, meets_b_k, n, m, i, j, top_k_prefix_posts, top_k_prefix_k, out, i_2, copy, x_iterator, x, out_2, i_3, test>>
     ELSE (pc' = ("L27_6") /\ UNCHANGED <<fault, posts, k, result, meets_b_posts, meets_b_k, n, m, i, j, top_k_prefix_posts, top_k_prefix_k, out, i_2, copy, x_iterator, x, out_2, i_3, test>>)

L69_8 ==   \* line 69
  /\ pc = "L69_8"
  /\ pc' = ("L69_7") /\ top_k_prefix_posts' = posts /\ top_k_prefix_k' = k /\ UNCHANGED <<fault, posts, k, result, meets_b_posts, meets_b_k, n, m, i, j, out, i_2, copy, x_iterator, x, out_2, i_3, test>>

L71_20 ==   \* line 71
  /\ pc = "L71_20"
  /\ pc' = ("L72_19") /\ copy' = <<>> /\ UNCHANGED <<fault, posts, k, result, meets_b_posts, meets_b_k, n, m, i, j, top_k_prefix_posts, top_k_prefix_k, out, i_2, x_iterator, x, out_2, i_3, test>>

L72_16 ==   \* line 72
  /\ pc = "L72_16"
  /\ pc' = (IF x_iterator # <<>> THEN "L72_18" ELSE "L75_15") /\ UNCHANGED <<fault, posts, k, result, meets_b_posts, meets_b_k, n, m, i, j, top_k_prefix_posts, top_k_prefix_k, out, i_2, copy, x_iterator, x, out_2, i_3, test>>

L72_18 ==   \* line 72
  /\ pc = "L72_18"
  /\ pc' = ("L73_17") /\ x' = Head(x_iterator) /\ x_iterator' = Tail(x_iterator) /\ UNCHANGED <<fault, posts, k, result, meets_b_posts, meets_b_k, n, m, i, j, top_k_prefix_posts, top_k_prefix_k, out, i_2, copy, out_2, i_3, test>>

L72_19 ==   \* line 72
  /\ pc = "L72_19"
  /\ pc' = ("L72_16") /\ x_iterator' = posts /\ UNCHANGED <<fault, posts, k, result, meets_b_posts, meets_b_k, n, m, i, j, top_k_prefix_posts, top_k_prefix_k, out, i_2, copy, x, out_2, i_3, test>>

L73_17 ==   \* line 73
  /\ pc = "L73_17"
  /\ pc' = ("L72_16") /\ copy' = Append(copy, x) /\ UNCHANGED <<fault, posts, k, result, meets_b_posts, meets_b_k, n, m, i, j, top_k_prefix_posts, top_k_prefix_k, out, i_2, x_iterator, x, out_2, i_3, test>>

L75_15 ==   \* line 75
  /\ pc = "L75_15"
  /\ IF ~((\A a_, b_ \in Posts : ((IF ~(((b_[1] > a_[1]) \/ ((b_[1] = a_[1]) /\ (b_[2] <= a_[2])))) THEN "Less" ELSE (IF ~(((a_[1] > b_[1]) \/ ((a_[1] = b_[1]) /\ (a_[2] <= b_[2])))) THEN "Greater" ELSE "Equal")) = Spec_order(a_, b_))))
     THEN pc' = "fault" /\ fault' = "the comparison breaks its ensures, line 75" /\ UNCHANGED <<posts, k, result, meets_b_posts, meets_b_k, n, m, i, j, top_k_prefix_posts, top_k_prefix_k, out, i_2, copy, x_iterator, x, out_2, i_3, test>>
     ELSE (pc' = ("L86_14") /\ copy' \in PermsBy(LAMBDA a_, b_ : (IF ~(((b_[1] > a_[1]) \/ ((b_[1] = a_[1]) /\ (b_[2] <= a_[2])))) THEN "Less" ELSE (IF ~(((a_[1] > b_[1]) \/ ((a_[1] = b_[1]) /\ (a_[2] <= b_[2])))) THEN "Greater" ELSE "Equal")), copy) /\ UNCHANGED <<fault, posts, k, result, meets_b_posts, meets_b_k, n, m, i, j, top_k_prefix_posts, top_k_prefix_k, out, i_2, x_iterator, x, out_2, i_3, test>>)

L86_14 ==   \* line 86
  /\ pc = "L86_14"
  /\ pc' = ("L87_13") /\ out_2' = <<>> /\ UNCHANGED <<fault, posts, k, result, meets_b_posts, meets_b_k, n, m, i, j, top_k_prefix_posts, top_k_prefix_k, out, i_2, copy, x_iterator, x, i_3, test>>

L87_13 ==   \* line 87
  /\ pc = "L87_13"
  /\ pc' = ("L88_10") /\ i_3' = 0 /\ UNCHANGED <<fault, posts, k, result, meets_b_posts, meets_b_k, n, m, i, j, top_k_prefix_posts, top_k_prefix_k, out, i_2, copy, x_iterator, x, out_2, test>>

L88_10 ==   \* line 88
  /\ pc = "L88_10"
  /\ pc' = (IF ((i_3 < k) /\ (i_3 < Len(copy))) THEN "L89_12" ELSE "L92_9") /\ UNCHANGED <<fault, posts, k, result, meets_b_posts, meets_b_k, n, m, i, j, top_k_prefix_posts, top_k_prefix_k, out, i_2, copy, x_iterator, x, out_2, i_3, test>>

L89_12 ==   \* line 89
  /\ pc = "L89_12"
  /\ IF ~(i_3 < Len(copy))
     THEN pc' = "fault" /\ fault' = "index out of bounds, line 89" /\ UNCHANGED <<posts, k, result, meets_b_posts, meets_b_k, n, m, i, j, top_k_prefix_posts, top_k_prefix_k, out, i_2, copy, x_iterator, x, out_2, i_3, test>>
     ELSE (pc' = ("L90_11") /\ out_2' = Append(out_2, copy[i_3 + 1]) /\ UNCHANGED <<fault, posts, k, result, meets_b_posts, meets_b_k, n, m, i, j, top_k_prefix_posts, top_k_prefix_k, out, i_2, copy, x_iterator, x, i_3, test>>)

L90_11 ==   \* line 90
  /\ pc = "L90_11"
  /\ IF ~(i_3 + 1 <= UMax)
     THEN pc' = "fault" /\ fault' = "overflow, line 90" /\ UNCHANGED <<posts, k, result, meets_b_posts, meets_b_k, n, m, i, j, top_k_prefix_posts, top_k_prefix_k, out, i_2, copy, x_iterator, x, out_2, i_3, test>>
     ELSE (pc' = ("L88_10") /\ i_3' = (i_3 + 1) /\ UNCHANGED <<fault, posts, k, result, meets_b_posts, meets_b_k, n, m, i, j, top_k_prefix_posts, top_k_prefix_k, out, i_2, copy, x_iterator, x, out_2, test>>)

L92_9 ==   \* line 92
  /\ pc = "L92_9"
  /\ pc' = ("done") /\ result' = out_2 /\ UNCHANGED <<fault, posts, k, meets_b_posts, meets_b_k, n, m, i, j, top_k_prefix_posts, top_k_prefix_k, out, i_2, copy, x_iterator, x, out_2, i_3, test>>

Next ==
  \/ L27_6
  \/ L28_5
  \/ L29_2
  \/ L30_4
  \/ L31_3
  \/ L33_1
  \/ L41_35
  \/ L42_34
  \/ L43_33
  \/ L44_29
  \/ L45_32
  \/ L46_31
  \/ L48_30
  \/ L50_28
  \/ L51_27
  \/ L52_23
  \/ L53_26
  \/ L54_25
  \/ L56_24
  \/ L59_22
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
  \/ L86_14
  \/ L87_13
  \/ L88_10
  \/ L89_12
  \/ L90_11
  \/ L92_9

Spec == Init /\ [][Next]_vars /\ WF_vars(Next)

NoFault == pc # "fault"
Ensures == pc = "done" => ((\A s_ \in PostLists : (Perm(posts, s_) => (Spec_Sorted(s_) => (result = Take(k, s_))))) /\ Spec_Top(posts, k, result))
Terminates == <>(pc = "done")
====
