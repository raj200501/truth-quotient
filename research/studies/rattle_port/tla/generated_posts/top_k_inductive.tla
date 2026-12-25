---- MODULE top_k_inductive ----
(* Written by rattle2tla.py; do not edit. *)
EXTENDS RattlePrelude

VARIABLES pc, fault, posts, k, result, meets_b_posts, meets_b_k, top_k_prefix_posts, top_k_prefix_k, copy, x_iterator, x, out, i, bound_i, test
vars == <<pc, fault, posts, k, result, meets_b_posts, meets_b_k, top_k_prefix_posts, top_k_prefix_k, copy, x_iterator, x, out, i, bound_i, test>>

Spec_Before(a_, b_) == ((b_[1] < a_[1]) \/ ((a_[1] = b_[1]) /\ (a_[2] <= b_[2])))
Spec_Sorted(l_) == Pairwise(Spec_Before, l_)
Spec_Separated(p_, t_) == (\A a_ \in Posts : (Mem(a_, p_) => (\A b_ \in Posts : (Mem(b_, t_) => Spec_Before(a_, b_)))))
Spec_B(xs_, k_) == (Spec_Sorted(Take(k_, xs_)) /\ Spec_Separated(Take(k_, xs_), Drop(k_, xs_)))
Spec_Top(xs_, k_, out_) == (\E rest_ \in PostLists : (Perm(xs_, (out_ \o rest_)) /\ Spec_Sorted(out_) /\ Spec_Separated(out_, rest_) /\ (Len(out_) = Min(k_, Len(xs_)))))
Spec_ahead(a_, b_) == (Less(b_[1], a_[1]) \/ (Same(a_[1], b_[1]) /\ Less(a_[2], b_[2])))
Spec_order(a_, b_) == ByTests(Spec_ahead(a_, b_), Spec_ahead(b_, a_))

Entry ==
  /\ pc = "L68_17"
  /\ fault = "none"
  /\ posts \in PostLists
  /\ k \in Nats
  /\ result = Undef
  /\ meets_b_posts = Undef
  /\ meets_b_k = Undef
  /\ top_k_prefix_posts = Undef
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
  /\ posts \in PostLists
  /\ copy \in PostLists
  /\ x_iterator \in PostLists
  /\ ((copy \o x_iterator) = posts)
  /\ k \in Nats
  /\ result = Undef
  /\ meets_b_posts = Undef
  /\ meets_b_k = Undef
  /\ top_k_prefix_posts = Undef
  /\ top_k_prefix_k = Undef
  /\ x = Undef
  /\ out = Undef
  /\ i = Undef
  /\ bound_i = Undef
  /\ test = Undef

Head_i ==
  /\ pc = "L88_4"
  /\ fault = "none"
  /\ posts \in PostLists
  /\ copy \in PostLists
  /\ Perm(posts, copy)
  /\ Spec_Sorted(copy)
  /\ out \in PostLists
  /\ k \in Nats
  /\ i \in Nats
  /\ (i <= k)
  /\ (out = Take(i, copy))
  /\ result = Undef
  /\ meets_b_posts = Undef
  /\ meets_b_k = Undef
  /\ top_k_prefix_posts = Undef
  /\ top_k_prefix_k = Undef
  /\ x_iterator = Undef
  /\ x = Undef
  /\ bound_i = Undef
  /\ test = Undef

Init == Entry \/ Head_x \/ Head_i

L68_15 ==   \* line 68
  /\ pc = "L68_15"
  /\ pc' = (IF test THEN "L69_2" ELSE "L71_14") /\ UNCHANGED <<fault, posts, k, result, meets_b_posts, meets_b_k, top_k_prefix_posts, top_k_prefix_k, copy, x_iterator, x, out, i, bound_i, test>>

L68_16 ==   \* line 68
  /\ pc = "L68_16"
  /\ IF ~({r_ \in BOOLEAN : ((r_ = TRUE) <=> Spec_B(meets_b_posts, meets_b_k))} # {})
     THEN pc' = "fault" /\ fault' = "no result in the bounds meets meets_b's ensures, line 68" /\ UNCHANGED <<posts, k, result, meets_b_posts, meets_b_k, top_k_prefix_posts, top_k_prefix_k, copy, x_iterator, x, out, i, bound_i, test>>
     ELSE (pc' = ("L68_15") /\ test' \in {r_ \in BOOLEAN : ((r_ = TRUE) <=> Spec_B(meets_b_posts, meets_b_k))} /\ UNCHANGED <<fault, posts, k, result, meets_b_posts, meets_b_k, top_k_prefix_posts, top_k_prefix_k, copy, x_iterator, x, out, i, bound_i>>)

L68_17 ==   \* line 68
  /\ pc = "L68_17"
  /\ pc' = ("L68_16") /\ meets_b_posts' = posts /\ meets_b_k' = k /\ UNCHANGED <<fault, posts, k, result, top_k_prefix_posts, top_k_prefix_k, copy, x_iterator, x, out, i, bound_i, test>>

L69_1 ==   \* line 69
  /\ pc = "L69_1"
  /\ IF ~(Spec_B(top_k_prefix_posts, top_k_prefix_k))
     THEN pc' = "fault" /\ fault' = "top_k_prefix called without its requires, line 69" /\ UNCHANGED <<posts, k, result, meets_b_posts, meets_b_k, top_k_prefix_posts, top_k_prefix_k, copy, x_iterator, x, out, i, bound_i, test>>
     ELSE IF ~({r_ \in PostLists : (\A s_ \in PostLists : (Perm(top_k_prefix_posts, s_) => (Spec_Sorted(s_) => (r_ = Take(top_k_prefix_k, s_))))) /\ Spec_Top(top_k_prefix_posts, top_k_prefix_k, r_)} # {})
        THEN pc' = "fault" /\ fault' = "no result in the bounds meets top_k_prefix's ensures, line 69" /\ UNCHANGED <<posts, k, result, meets_b_posts, meets_b_k, top_k_prefix_posts, top_k_prefix_k, copy, x_iterator, x, out, i, bound_i, test>>
        ELSE (pc' = ("done") /\ result' \in {r_ \in PostLists : (\A s_ \in PostLists : (Perm(top_k_prefix_posts, s_) => (Spec_Sorted(s_) => (r_ = Take(top_k_prefix_k, s_))))) /\ Spec_Top(top_k_prefix_posts, top_k_prefix_k, r_)} /\ UNCHANGED <<fault, posts, k, meets_b_posts, meets_b_k, top_k_prefix_posts, top_k_prefix_k, copy, x_iterator, x, out, i, bound_i, test>>)

L69_2 ==   \* line 69
  /\ pc = "L69_2"
  /\ pc' = ("L69_1") /\ top_k_prefix_posts' = posts /\ top_k_prefix_k' = k /\ UNCHANGED <<fault, posts, k, result, meets_b_posts, meets_b_k, copy, x_iterator, x, out, i, bound_i, test>>

L71_14 ==   \* line 71
  /\ pc = "L71_14"
  /\ pc' = ("L72_13") /\ copy' = <<>> /\ UNCHANGED <<fault, posts, k, result, meets_b_posts, meets_b_k, top_k_prefix_posts, top_k_prefix_k, x_iterator, x, out, i, bound_i, test>>

L72_10 ==   \* line 72
  /\ pc = "L72_10"
  /\ pc' = (IF x_iterator # <<>> THEN "L72_12" ELSE "L75_9") /\ UNCHANGED <<fault, posts, k, result, meets_b_posts, meets_b_k, top_k_prefix_posts, top_k_prefix_k, copy, x_iterator, x, out, i, bound_i, test>>

L72_12 ==   \* line 72
  /\ pc = "L72_12"
  /\ pc' = ("L73_11") /\ x' = Head(x_iterator) /\ x_iterator' = Tail(x_iterator) /\ UNCHANGED <<fault, posts, k, result, meets_b_posts, meets_b_k, top_k_prefix_posts, top_k_prefix_k, copy, out, i, bound_i, test>>

L72_13 ==   \* line 72
  /\ pc = "L72_13"
  /\ pc' = ("L72_10") /\ x_iterator' = posts /\ UNCHANGED <<fault, posts, k, result, meets_b_posts, meets_b_k, top_k_prefix_posts, top_k_prefix_k, copy, x, out, i, bound_i, test>>

L73_11 ==   \* line 73
  /\ pc = "L73_11"
  /\ pc' = ("L72_10") /\ copy' = Append(copy, x) /\ UNCHANGED <<fault, posts, k, result, meets_b_posts, meets_b_k, top_k_prefix_posts, top_k_prefix_k, x_iterator, x, out, i, bound_i, test>>

L75_9 ==   \* line 75
  /\ pc = "L75_9"
  /\ IF ~((\A a_, b_ \in Posts : (Cardinality({r_ \in BOOLEAN : ((r_ = TRUE) <=> Spec_Before(b_, a_))}) = 1)))
     THEN pc' = "fault" /\ fault' = "before's contract does not fix its result, line 78" /\ UNCHANGED <<posts, k, result, meets_b_posts, meets_b_k, top_k_prefix_posts, top_k_prefix_k, copy, x_iterator, x, out, i, bound_i, test>>
     ELSE IF ~((\A a_, b_ \in Posts : ((~(~((CHOOSE r_ \in BOOLEAN : ((r_ = TRUE) <=> Spec_Before(b_, a_))))) => (Cardinality({r_ \in BOOLEAN : ((r_ = TRUE) <=> Spec_Before(a_, b_))}) = 1)))))
        THEN pc' = "fault" /\ fault' = "before's contract does not fix its result, line 80" /\ UNCHANGED <<posts, k, result, meets_b_posts, meets_b_k, top_k_prefix_posts, top_k_prefix_k, copy, x_iterator, x, out, i, bound_i, test>>
        ELSE IF ~((\A a_, b_ \in Posts : \E o_ \in {(IF ~((CHOOSE r_ \in BOOLEAN : ((r_ = TRUE) <=> Spec_Before(b_, a_)))) THEN "Less" ELSE (IF ~((CHOOSE r_ \in BOOLEAN : ((r_ = TRUE) <=> Spec_Before(a_, b_)))) THEN "Greater" ELSE "Equal"))} : (o_ = Spec_order(a_, b_))))
           THEN pc' = "fault" /\ fault' = "the comparison breaks its ensures, line 75" /\ UNCHANGED <<posts, k, result, meets_b_posts, meets_b_k, top_k_prefix_posts, top_k_prefix_k, copy, x_iterator, x, out, i, bound_i, test>>
           ELSE IF ~((\A a_, b_ \in Posts : Cardinality({o_ \in {"Less", "Equal", "Greater"} : (o_ = Spec_order(a_, b_))}) = 1))
              THEN pc' = "fault" /\ fault' = "the comparison's contract does not fix it, line 75" /\ UNCHANGED <<posts, k, result, meets_b_posts, meets_b_k, top_k_prefix_posts, top_k_prefix_k, copy, x_iterator, x, out, i, bound_i, test>>
              ELSE (pc' = ("L86_8") /\ copy' \in PermsBy(LAMBDA a_, b_ : (CHOOSE o_ \in {"Less", "Equal", "Greater"} : (o_ = Spec_order(a_, b_))), copy) /\ UNCHANGED <<fault, posts, k, result, meets_b_posts, meets_b_k, top_k_prefix_posts, top_k_prefix_k, x_iterator, x, out, i, bound_i, test>>)

L86_8 ==   \* line 86
  /\ pc = "L86_8"
  /\ pc' = ("L87_7") /\ out' = <<>> /\ UNCHANGED <<fault, posts, k, result, meets_b_posts, meets_b_k, top_k_prefix_posts, top_k_prefix_k, copy, x_iterator, x, i, bound_i, test>>

L87_7 ==   \* line 87
  /\ pc = "L87_7"
  /\ pc' = ("L88_4") /\ i' = 0 /\ UNCHANGED <<fault, posts, k, result, meets_b_posts, meets_b_k, top_k_prefix_posts, top_k_prefix_k, copy, x_iterator, x, out, bound_i, test>>

L88_4 ==   \* line 88
  /\ pc = "L88_4"
  /\ pc' = (IF ((i < k) /\ (i < Len(copy))) THEN "L89_6" ELSE "L92_3") /\ bound_i' = (IF ((i < k) /\ (i < Len(copy))) THEN Monus(k, i) ELSE Undef) /\ UNCHANGED <<fault, posts, k, result, meets_b_posts, meets_b_k, top_k_prefix_posts, top_k_prefix_k, copy, x_iterator, x, out, i, test>>

L89_6 ==   \* line 89
  /\ pc = "L89_6"
  /\ IF ~(i < Len(copy))
     THEN pc' = "fault" /\ fault' = "index out of bounds, line 89" /\ UNCHANGED <<posts, k, result, meets_b_posts, meets_b_k, top_k_prefix_posts, top_k_prefix_k, copy, x_iterator, x, out, i, bound_i, test>>
     ELSE (pc' = ("L90_5") /\ out' = Append(out, copy[i + 1]) /\ UNCHANGED <<fault, posts, k, result, meets_b_posts, meets_b_k, top_k_prefix_posts, top_k_prefix_k, copy, x_iterator, x, i, bound_i, test>>)

L90_5 ==   \* line 90
  /\ pc = "L90_5"
  /\ IF ~(i + 1 <= UMax)
     THEN pc' = "fault" /\ fault' = "overflow, line 90" /\ UNCHANGED <<posts, k, result, meets_b_posts, meets_b_k, top_k_prefix_posts, top_k_prefix_k, copy, x_iterator, x, out, i, bound_i, test>>
     ELSE (pc' = ("L88_4") /\ i' = (i + 1) /\ UNCHANGED <<fault, posts, k, result, meets_b_posts, meets_b_k, top_k_prefix_posts, top_k_prefix_k, copy, x_iterator, x, out, bound_i, test>>)

L92_3 ==   \* line 92
  /\ pc = "L92_3"
  /\ pc' = ("done") /\ result' = out /\ UNCHANGED <<fault, posts, k, meets_b_posts, meets_b_k, top_k_prefix_posts, top_k_prefix_k, copy, x_iterator, x, out, i, bound_i, test>>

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
  \/ L86_8
  \/ L87_7
  \/ L88_4
  \/ L89_6
  \/ L90_5
  \/ L92_3

Spec == Init /\ [][Next]_vars

NoFault == pc # "fault"
Ensures == pc = "done" => ((\A s_ \in PostLists : (Perm(posts, s_) => (Spec_Sorted(s_) => (result = Take(k, s_))))) /\ Spec_Top(posts, k, result))
Invariant_x == pc = "L72_10" => (((copy \o x_iterator) = posts))
Invariant_i == pc = "L88_4" => (Perm(posts, copy) /\ Spec_Sorted(copy) /\ (i <= k) /\ (out = Take(i, copy)))
Measure_i == pc = "L88_4" /\ bound_i # Undef => Monus(k, i) < bound_i
====
