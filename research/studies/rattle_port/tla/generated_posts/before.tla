---- MODULE before ----
(* Written by rattle2tla.py; do not edit. *)
EXTENDS RattlePrelude

VARIABLES pc, fault, a, b, result
vars == <<pc, fault, a, b, result>>

Spec_Before(a_, b_) == ((b_[1] < a_[1]) \/ ((a_[1] = b_[1]) /\ (a_[2] <= b_[2])))
Spec_Sorted(l_) == Pairwise(Spec_Before, l_)
Spec_Separated(p_, t_) == (\A a_ \in Posts : (Mem(a_, p_) => (\A b_ \in Posts : (Mem(b_, t_) => Spec_Before(a_, b_)))))
Spec_B(xs_, k_) == (Spec_Sorted(Take(k_, xs_)) /\ Spec_Separated(Take(k_, xs_), Drop(k_, xs_)))
Spec_Top(xs_, k_, out_) == (\E rest_ \in PostLists : (Perm(xs_, (out_ \o rest_)) /\ Spec_Sorted(out_) /\ Spec_Separated(out_, rest_) /\ (Len(out_) = Min(k_, Len(xs_)))))
Spec_ahead(a_, b_) == (Less(b_[1], a_[1]) \/ (Same(a_[1], b_[1]) /\ Less(a_[2], b_[2])))
Spec_order(a_, b_) == ByTests(Spec_ahead(a_, b_), Spec_ahead(b_, a_))

Requires == TRUE

Init ==
  /\ pc = "L17_1"
  /\ fault = "none"
  /\ a \in Posts
  /\ b \in Posts
  /\ result = Undef
  /\ Requires

L17_1 ==   \* line 17
  /\ pc = "L17_1"
  /\ pc' = ("done") /\ result' = ((a[1] > b[1]) \/ ((a[1] = b[1]) /\ (a[2] <= b[2]))) /\ UNCHANGED <<fault, a, b>>

Next ==
  \/ L17_1

Spec == Init /\ [][Next]_vars /\ WF_vars(Next)

NoFault == pc # "fault"
Ensures == pc = "done" => (((result = TRUE) <=> Spec_Before(a, b)))
Terminates == <>(pc = "done")
====
