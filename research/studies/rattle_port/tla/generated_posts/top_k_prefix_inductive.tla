---- MODULE top_k_prefix_inductive ----
(* Written by rattle2tla.py; do not edit. *)
EXTENDS RattlePrelude

VARIABLES pc, fault, posts, k, result, out, i, bound_i
vars == <<pc, fault, posts, k, result, out, i, bound_i>>

Spec_Before(a_, b_) == ((b_[1] < a_[1]) \/ ((a_[1] = b_[1]) /\ (a_[2] <= b_[2])))
Spec_Sorted(l_) == Pairwise(Spec_Before, l_)
Spec_Separated(p_, t_) == (\A a_ \in Posts : (Mem(a_, p_) => (\A b_ \in Posts : (Mem(b_, t_) => Spec_Before(a_, b_)))))
Spec_B(xs_, k_) == (Spec_Sorted(Take(k_, xs_)) /\ Spec_Separated(Take(k_, xs_), Drop(k_, xs_)))
Spec_Top(xs_, k_, out_) == (\E rest_ \in PostLists : (Perm(xs_, (out_ \o rest_)) /\ Spec_Sorted(out_) /\ Spec_Separated(out_, rest_) /\ (Len(out_) = Min(k_, Len(xs_)))))
Spec_ahead(a_, b_) == (Less(b_[1], a_[1]) \/ (Same(a_[1], b_[1]) /\ Less(a_[2], b_[2])))
Spec_order(a_, b_) == ByTests(Spec_ahead(a_, b_), Spec_ahead(b_, a_))

Entry ==
  /\ pc = "L27_6"
  /\ fault = "none"
  /\ posts \in PostLists
  /\ k \in Nats
  /\ Spec_B(posts, k)
  /\ result = Undef
  /\ out = Undef
  /\ i = Undef
  /\ bound_i = Undef

Head_i ==
  /\ pc = "L29_2"
  /\ fault = "none"
  /\ posts \in PostLists
  /\ out \in PostLists
  /\ k \in Nats
  /\ Spec_B(posts, k)
  /\ i \in Nats
  /\ (i <= k)
  /\ (out = Take(i, posts))
  /\ result = Undef
  /\ bound_i = Undef

Init == Entry \/ Head_i

L27_6 ==   \* line 27
  /\ pc = "L27_6"
  /\ pc' = ("L28_5") /\ out' = <<>> /\ UNCHANGED <<fault, posts, k, result, i, bound_i>>

L28_5 ==   \* line 28
  /\ pc = "L28_5"
  /\ pc' = ("L29_2") /\ i' = 0 /\ UNCHANGED <<fault, posts, k, result, out, bound_i>>

L29_2 ==   \* line 29
  /\ pc = "L29_2"
  /\ pc' = (IF ((i < k) /\ (i < Len(posts))) THEN "L30_4" ELSE "L33_1") /\ bound_i' = (IF ((i < k) /\ (i < Len(posts))) THEN Monus(k, i) ELSE Undef) /\ UNCHANGED <<fault, posts, k, result, out, i>>

L30_4 ==   \* line 30
  /\ pc = "L30_4"
  /\ IF ~(i < Len(posts))
     THEN pc' = "fault" /\ fault' = "index out of bounds, line 30" /\ UNCHANGED <<posts, k, result, out, i, bound_i>>
     ELSE (pc' = ("L31_3") /\ out' = Append(out, posts[i + 1]) /\ UNCHANGED <<fault, posts, k, result, i, bound_i>>)

L31_3 ==   \* line 31
  /\ pc = "L31_3"
  /\ IF ~(i + 1 <= UMax)
     THEN pc' = "fault" /\ fault' = "overflow, line 31" /\ UNCHANGED <<posts, k, result, out, i, bound_i>>
     ELSE (pc' = ("L29_2") /\ i' = (i + 1) /\ UNCHANGED <<fault, posts, k, result, out, bound_i>>)

L33_1 ==   \* line 33
  /\ pc = "L33_1"
  /\ pc' = ("done") /\ result' = out /\ UNCHANGED <<fault, posts, k, out, i, bound_i>>

Next ==
  \/ L27_6
  \/ L28_5
  \/ L29_2
  \/ L30_4
  \/ L31_3
  \/ L33_1

Spec == Init /\ [][Next]_vars

NoFault == pc # "fault"
Ensures == pc = "done" => ((\A s_ \in PostLists : (Perm(posts, s_) => (Spec_Sorted(s_) => (result = Take(k, s_))))) /\ Spec_Top(posts, k, result))
Invariant_i == pc = "L29_2" => (Spec_B(posts, k) /\ (i <= k) /\ (out = Take(i, posts)))
Measure_i == pc = "L29_2" /\ bound_i # Undef => Monus(k, i) < bound_i
====
