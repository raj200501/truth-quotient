---- MODULE top_k_prefix ----
(* Written by rattle2tla.py; do not edit. *)
EXTENDS RattlePrelude

VARIABLES pc, fault, keys, k, result, out, i
vars == <<pc, fault, keys, k, result, out, i>>

Spec_Sorted(l_) == Pairwise(LAMBDA a_, b_ : (a_ <= b_), l_)
Spec_Separated(p_, t_) == (\A a_ \in Nats : (Mem(a_, p_) => (\A b_ \in Nats : (Mem(b_, t_) => (a_ <= b_)))))
Spec_B(xs_, k_) == (Spec_Sorted(Take(k_, xs_)) /\ Spec_Separated(Take(k_, xs_), Drop(k_, xs_)))
Spec_Top(xs_, k_, out_) == (\E rest_ \in Lists : (Perm(xs_, (out_ \o rest_)) /\ Spec_Sorted(out_) /\ Spec_Separated(out_, rest_) /\ (Len(out_) = Min(k_, Len(xs_)))))

Requires == Spec_B(keys, k)

Init ==
  /\ pc = "L22_6"
  /\ fault = "none"
  /\ keys \in Lists
  /\ k \in Nats
  /\ result = Undef
  /\ out = Undef
  /\ i = Undef
  /\ Requires

L22_6 ==   \* line 22
  /\ pc = "L22_6"
  /\ pc' = ("L23_5") /\ out' = <<>> /\ UNCHANGED <<fault, keys, k, result, i>>

L23_5 ==   \* line 23
  /\ pc = "L23_5"
  /\ pc' = ("L24_2") /\ i' = 0 /\ UNCHANGED <<fault, keys, k, result, out>>

L24_2 ==   \* line 24
  /\ pc = "L24_2"
  /\ pc' = (IF ((i < k) /\ (i < Len(keys))) THEN "L25_4" ELSE "L28_1") /\ UNCHANGED <<fault, keys, k, result, out, i>>

L25_4 ==   \* line 25
  /\ pc = "L25_4"
  /\ IF ~(i < Len(keys))
     THEN pc' = "fault" /\ fault' = "index out of bounds, line 25" /\ UNCHANGED <<keys, k, result, out, i>>
     ELSE (pc' = ("L26_3") /\ out' = Append(out, keys[i + 1]) /\ UNCHANGED <<fault, keys, k, result, i>>)

L26_3 ==   \* line 26
  /\ pc = "L26_3"
  /\ IF ~(i + 1 <= UMax)
     THEN pc' = "fault" /\ fault' = "overflow, line 26" /\ UNCHANGED <<keys, k, result, out, i>>
     ELSE (pc' = ("L24_2") /\ i' = (i + 1) /\ UNCHANGED <<fault, keys, k, result, out>>)

L28_1 ==   \* line 28
  /\ pc = "L28_1"
  /\ pc' = ("done") /\ result' = out /\ UNCHANGED <<fault, keys, k, out, i>>

Next ==
  \/ L22_6
  \/ L23_5
  \/ L24_2
  \/ L25_4
  \/ L26_3
  \/ L28_1

Spec == Init /\ [][Next]_vars /\ WF_vars(Next)

NoFault == pc # "fault"
Ensures == pc = "done" => ((\A s_ \in Lists : (Perm(keys, s_) => (Spec_Sorted(s_) => (result = Take(k, s_))))) /\ Spec_Top(keys, k, result))
Terminates == <>(pc = "done")
====
