---- MODULE top_k_prefix ----
(* Written by rattle2tla.py; do not edit. *)
EXTENDS RattlePrelude

VARIABLES pc, fault, keys, k, result, out, i
vars == <<pc, fault, keys, k, result, out, i>>

Spec_Sorted(l_) == Pairwise(LAMBDA a_, b_ : (a_ <= b_), l_)
Spec_Separated(p_, t_) == (\A a_ \in Nats : (Mem(a_, p_) => (\A b_ \in Nats : (Mem(b_, t_) => (a_ <= b_)))))
Spec_B(xs_, k_) == (Spec_Sorted(Take(k_, xs_)) /\ Spec_Separated(Take(k_, xs_), Drop(k_, xs_)))

Requires == Spec_B(keys, k)

Init ==
  /\ pc = "L21_6"
  /\ fault = "none"
  /\ keys \in Lists
  /\ k \in Nats
  /\ result = Undef
  /\ out = Undef
  /\ i = Undef
  /\ Requires

L21_6 ==   \* line 21
  /\ pc = "L21_6"
  /\ pc' = ("L22_5") /\ out' = <<>> /\ UNCHANGED <<fault, keys, k, result, i>>

L22_5 ==   \* line 22
  /\ pc = "L22_5"
  /\ pc' = ("L23_2") /\ i' = 0 /\ UNCHANGED <<fault, keys, k, result, out>>

L23_2 ==   \* line 23
  /\ pc = "L23_2"
  /\ pc' = (IF ((i < k) /\ (i < Len(keys))) THEN "L24_4" ELSE "L27_1") /\ UNCHANGED <<fault, keys, k, result, out, i>>

L24_4 ==   \* line 24
  /\ pc = "L24_4"
  /\ IF ~(i < Len(keys))
     THEN pc' = "fault" /\ fault' = "index out of bounds, line 24" /\ UNCHANGED <<keys, k, result, out, i>>
     ELSE (pc' = ("L25_3") /\ out' = Append(out, keys[i + 1]) /\ UNCHANGED <<fault, keys, k, result, i>>)

L25_3 ==   \* line 25
  /\ pc = "L25_3"
  /\ IF ~(i + 1 <= UMax)
     THEN pc' = "fault" /\ fault' = "overflow, line 25" /\ UNCHANGED <<keys, k, result, out, i>>
     ELSE (pc' = ("L23_2") /\ i' = (i + 1) /\ UNCHANGED <<fault, keys, k, result, out>>)

L27_1 ==   \* line 27
  /\ pc = "L27_1"
  /\ pc' = ("done") /\ result' = out /\ UNCHANGED <<fault, keys, k, out, i>>

Next ==
  \/ L21_6
  \/ L22_5
  \/ L23_2
  \/ L24_4
  \/ L25_3
  \/ L27_1

Spec == Init /\ [][Next]_vars /\ WF_vars(Next)

NoFault == pc # "fault"
Ensures == pc = "done" => ((\A s_ \in Lists : (Perm(keys, s_) => (Spec_Sorted(s_) => (result = Take(k, s_))))))
Terminates == <>(pc = "done")
====
