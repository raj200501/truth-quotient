import Std

/-!
Counting `while` loops for `tq`.

`i = 0` / `while i < n:` / body / `i += 1` runs its body for i = 0, 1, ..., n - 1.
`whileCount` models it as recursion on `n - i`, so Lean sees that it ends. The
two theorems below turn such a loop into a fold, so every shape proved for
`for` loops (LoopShapes.lean, DictShapes.lean) applies to it unchanged:

| Python | Theorem |
|---|---|
| `i = 0` / `while i < n:` / `s = step(s, i)` / `i += 1` | `whileCount_eq_range`: a fold over `range(n)` |
| the same with `n = len(xs)` and a body that reads only `xs[i]` | `range_foldl_getD`: a fold over `xs` |

The recognizer accepts the loop only if nothing else in the body writes `i`,
`n` or `xs`, the body has no `continue` (which would skip `i += 1`), and `i`
is not read after the loop (the `while` leaves it at `n`, the fold does not
model it). Early exit (`return`, `break`) is carried in the fold's state, as
in `LoopShapes.searchLoop`.
-/

namespace TruthQuotient.WhileShapes

def whileCount {σ : Type} (n : Nat) (step : σ → Nat → σ) (i : Nat) (s : σ) : σ :=
  if i < n then whileCount n step (i + 1) (step s i) else s
termination_by n - i

theorem whileCount_eq_range' {σ : Type} (n : Nat) (step : σ → Nat → σ) (i : Nat) (s : σ) :
    whileCount n step i s = (List.range' i (n - i)).foldl step s := by
  induction h : n - i generalizing i s with
  | zero =>
    unfold whileCount
    have : ¬ i < n := by omega
    simp [this]
  | succ k ih =>
    unfold whileCount
    have hi : i < n := by omega
    simp only [hi, if_true]
    rw [ih (i + 1) (step s i) (by omega), List.range'_succ, List.foldl_cons]

theorem whileCount_eq_range {σ : Type} (n : Nat) (step : σ → Nat → σ) (s : σ) :
    whileCount n step 0 s = (List.range n).foldl step s := by
  rw [whileCount_eq_range', List.range_eq_range']
  simp

theorem range'_foldl_getD {α σ : Type} (g : σ → α → σ) (d : α) (ys : List α) (pre : List α) (s : σ) :
    (List.range' pre.length ys.length).foldl (fun s i => g s ((pre ++ ys).getD i d)) s = ys.foldl g s := by
  induction ys generalizing pre s with
  | nil => rfl
  | cons y ys ih =>
    rw [List.length_cons, List.range'_succ, List.foldl_cons, List.foldl_cons]
    have hget : (pre ++ y :: ys).getD pre.length d = y := by
      simp [List.getD_eq_getElem?_getD, List.getElem?_append_right]
    rw [hget]
    have := ih (pre ++ [y]) (g s y)
    simp only [List.length_append, List.length_singleton, List.append_assoc, List.singleton_append] at this
    exact this

/-- A counting loop over `xs` whose body reads only `xs[i]` is a fold over `xs`. -/
theorem range_foldl_getD {α σ : Type} (g : σ → α → σ) (d : α) (xs : List α) (s : σ) :
    (List.range xs.length).foldl (fun s i => g s (xs.getD i d)) s = xs.foldl g s := by
  rw [List.range_eq_range']
  simpa using range'_foldl_getD g d xs [] s

end TruthQuotient.WhileShapes

#print axioms TruthQuotient.WhileShapes.whileCount_eq_range
#print axioms TruthQuotient.WhileShapes.range_foldl_getD
