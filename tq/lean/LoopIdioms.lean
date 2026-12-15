import Std

/-!
Loop and recursion idioms for `tq verify-change --sliced`.

Each definition below transliterates one fixed Python shape as a state machine
(a `List.foldl` step over an explicit state) or as structural recursion. Each
theorem proves, once and for every input list, that the shape returns the same
list as `List.take`. The Python recognizer in `tq/loop_idioms.py` maps a source
loop to one of these models; that mapping is trusted, like the rest of the AST
lowerer, and every lowering is also falsified against the original Python
function on exhaustive small inputs before it is accepted. The invariant of
each fold is stated in its `_inv` lemma: the machine proposes the shape, the
kernel checks the invariant.

The domain is `k : Nat`, matching the certificate domain (nonnegative `k`).
-/

namespace TruthQuotient

/-- `acc = []` / `for x in xs:` / `if len(acc) >= k: break` / `acc.append(x)`.
State: (acc, stopped). -/
def breakTakeStep (k : Nat) (s : List α × Bool) (x : α) : List α × Bool :=
  if s.2 then s else if k ≤ s.1.length then (s.1, true) else (s.1 ++ [x], false)

def breakTake (k : Nat) (xs : List α) : List α :=
  (xs.foldl (breakTakeStep k) ([], false)).1

theorem breakTake_stopped (k : Nat) (xs acc : List α) :
    xs.foldl (breakTakeStep k) (acc, true) = (acc, true) := by
  induction xs with
  | nil => rfl
  | cons x xs ih => simpa [List.foldl, breakTakeStep] using ih

theorem breakTake_inv (k : Nat) (xs acc : List α) (h : acc.length ≤ k) :
    (xs.foldl (breakTakeStep k) (acc, false)).1 = acc ++ xs.take (k - acc.length) := by
  induction xs generalizing acc with
  | nil => simp
  | cons x xs ih =>
    by_cases hk : k ≤ acc.length
    · have he : k - acc.length = 0 := by omega
      simp [List.foldl, breakTakeStep, hk, he, breakTake_stopped]
    · have hs : k - acc.length = (k - (acc.length + 1)) + 1 := by omega
      have hl : (acc ++ [x]).length ≤ k := by simp; omega
      simp only [List.foldl, breakTakeStep, hk, if_false, Bool.false_eq_true]
      rw [ih (acc ++ [x]) hl, hs]
      simp

theorem breakTake_eq_take (k : Nat) (xs : List α) : breakTake k xs = xs.take k := by
  simpa [breakTake] using breakTake_inv k xs [] (Nat.zero_le k)

/-- As `breakTake`, with the test `len(acc) == k`. -/
def breakTakeEqStep (k : Nat) (s : List α × Bool) (x : α) : List α × Bool :=
  if s.2 then s else if s.1.length = k then (s.1, true) else (s.1 ++ [x], false)

def breakTakeEq (k : Nat) (xs : List α) : List α :=
  (xs.foldl (breakTakeEqStep k) ([], false)).1

theorem breakTakeEq_stopped (k : Nat) (xs acc : List α) :
    xs.foldl (breakTakeEqStep k) (acc, true) = (acc, true) := by
  induction xs with
  | nil => rfl
  | cons x xs ih => simpa [List.foldl, breakTakeEqStep] using ih

theorem breakTakeEq_inv (k : Nat) (xs acc : List α) (h : acc.length ≤ k) :
    (xs.foldl (breakTakeEqStep k) (acc, false)).1 = acc ++ xs.take (k - acc.length) := by
  induction xs generalizing acc with
  | nil => simp
  | cons x xs ih =>
    by_cases hk : acc.length = k
    · have he : k - acc.length = 0 := by omega
      simp [List.foldl, breakTakeEqStep, hk, breakTakeEq_stopped]
    · have hs : k - acc.length = (k - (acc.length + 1)) + 1 := by omega
      have hl : (acc ++ [x]).length ≤ k := by simp; omega
      simp only [List.foldl, breakTakeEqStep, hk, if_false, Bool.false_eq_true]
      rw [ih (acc ++ [x]) hl, hs]
      simp

theorem breakTakeEq_eq_take (k : Nat) (xs : List α) : breakTakeEq k xs = xs.take k := by
  simpa [breakTakeEq] using breakTakeEq_inv k xs [] (Nat.zero_le k)

/-- `for i, x in enumerate(xs):` / `if i >= k: break` / `acc.append(x)`.
State: (acc, i, stopped); `enumerate` advances `i` on every element. -/
def enumBreakTakeStep (k : Nat) (s : List α × Nat × Bool) (x : α) : List α × Nat × Bool :=
  if s.2.2 then (s.1, s.2.1 + 1, true)
  else if k ≤ s.2.1 then (s.1, s.2.1 + 1, true)
  else (s.1 ++ [x], s.2.1 + 1, false)

def enumBreakTake (k : Nat) (xs : List α) : List α :=
  (xs.foldl (enumBreakTakeStep k) ([], 0, false)).1

theorem enumBreakTake_stopped (k i : Nat) (xs acc : List α) :
    (xs.foldl (enumBreakTakeStep k) (acc, i, true)).1 = acc := by
  induction xs generalizing i with
  | nil => rfl
  | cons x xs ih => simpa [List.foldl, enumBreakTakeStep] using ih (i + 1)

theorem enumBreakTake_inv (k : Nat) (xs acc : List α) (h : acc.length ≤ k) :
    (xs.foldl (enumBreakTakeStep k) (acc, acc.length, false)).1 = acc ++ xs.take (k - acc.length) := by
  induction xs generalizing acc with
  | nil => simp
  | cons x xs ih =>
    by_cases hk : k ≤ acc.length
    · have he : k - acc.length = 0 := by omega
      simp [List.foldl, enumBreakTakeStep, hk, he, enumBreakTake_stopped]
    · have hs : k - acc.length = (k - (acc.length + 1)) + 1 := by omega
      have hl : (acc ++ [x]).length ≤ k := by simp; omega
      have hi : acc.length + 1 = (acc ++ [x]).length := by simp
      simp only [List.foldl, enumBreakTakeStep, hk, if_false, Bool.false_eq_true]
      rw [hi, ih (acc ++ [x]) hl, hs]
      simp

theorem enumBreakTake_eq_take (k : Nat) (xs : List α) : enumBreakTake k xs = xs.take k := by
  simpa [enumBreakTake] using enumBreakTake_inv k xs [] (Nat.zero_le k)

/-- `for i, x in enumerate(xs):` / `if i < k: acc.append(x)` (no early exit).
State: (acc, i). -/
def enumFilterTakeStep (k : Nat) (s : List α × Nat) (x : α) : List α × Nat :=
  (if s.2 < k then s.1 ++ [x] else s.1, s.2 + 1)

def enumFilterTake (k : Nat) (xs : List α) : List α :=
  (xs.foldl (enumFilterTakeStep k) ([], 0)).1

theorem enumFilterTake_inv (k i : Nat) (xs acc : List α) :
    (xs.foldl (enumFilterTakeStep k) (acc, i)).1 = acc ++ xs.take (k - i) := by
  induction xs generalizing acc i with
  | nil => simp
  | cons x xs ih =>
    by_cases hk : i < k
    · have hs : k - i = (k - (i + 1)) + 1 := by omega
      simp only [List.foldl, enumFilterTakeStep, hk, if_true]
      rw [ih (i + 1) (acc ++ [x]), hs]
      simp
    · have he : k - i = 0 := by omega
      have he' : k - (i + 1) = 0 := by omega
      simp only [List.foldl, enumFilterTakeStep, hk, if_false]
      rw [ih (i + 1) acc, he, he']
      simp

theorem enumFilterTake_eq_take (k : Nat) (xs : List α) : enumFilterTake k xs = xs.take k := by
  simpa [enumFilterTake] using enumFilterTake_inv k 0 xs []

/-- `def f(xs, k):` / `if k <= 0 or not xs: return []` /
`return [xs[0]] + f(xs[1:], k - 1)`. Structural recursion on `xs`. -/
def recTake : List α → Nat → List α
  | [], _ => []
  | _ :: _, 0 => []
  | x :: xs, k + 1 => [x] ++ recTake xs k

theorem recTake_eq_take (xs : List α) (k : Nat) : recTake xs k = xs.take k := by
  induction xs generalizing k with
  | nil => simp [recTake]
  | cons x xs ih => cases k <;> simp [recTake, ih]

end TruthQuotient

#print axioms TruthQuotient.breakTake_eq_take
#print axioms TruthQuotient.breakTakeEq_eq_take
#print axioms TruthQuotient.enumBreakTake_eq_take
#print axioms TruthQuotient.enumFilterTake_eq_take
#print axioms TruthQuotient.recTake_eq_take
