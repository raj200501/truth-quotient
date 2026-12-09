namespace TruthQuotient

-- A unit is an output-list slot write or a rank-key evaluation. Sorting
-- additionally pays arbitrary nonnegative internal work (e.g. comparisons
-- and moves). This is an abstract operation model, not CPU instructions.
-- Header allocation, indexing, variable bindings, and control overhead are
-- outside the model. Both sort and take allocate a fresh outer list.
def freshResult : SourceExpr → Prop
  | .input => False
  | .sort _ => True
  | .take _ => True

def operationCost (sortWork : List Post → Nat) : SourceExpr → List Post → Nat → Nat
  | .input, _, _ => 0
  | .sort e, xs, k =>
      operationCost sortWork e xs k + 2 * (evalSource e xs k).length +
        sortWork (evalSource e xs k)
  | .take e, xs, k => operationCost sortWork e xs k + min k (evalSource e xs k).length

-- This quantifies over the whole recursive grammar, with no depth bound.
theorem fresh_output_lower_bound (sortWork : List Post → Nat) (e : SourceExpr)
    (xs : List Post) (k : Nat) (hf : freshResult e) :
    (evalSource e xs k).length ≤ operationCost sortWork e xs k := by
  cases e with
  | input => exact False.elim hf
  | sort e =>
    simp only [evalSource, sort_length, operationCost]
    omega
  | take e =>
    simp only [evalSource, List.length_take, operationCost]
    omega

theorem prefix_cost (sortWork : List Post → Nat) (xs : List Post) (k : Nat) :
    operationCost sortWork (.take .input) xs k = min k xs.length := by
  simp [operationCost, evalSource]

theorem prefix_minimum (sortWork : List Post → Nat) (e : SourceExpr)
    (xs : List Post) (k : Nat) (hf : freshResult e)
    (he : evalSource e xs k = xs.take k) :
    operationCost sortWork (.take .input) xs k ≤ operationCost sortWork e xs k := by
  have bound := fresh_output_lower_bound sortWork e xs k hf
  rw [he, List.length_take] at bound
  simpa only [prefix_cost] using bound

-- Guard and fallback work is included equally on both sides. This compares
-- policies with the SAME check and fallback, not all possible dispatchers.
def policyCost (sortWork : List Post → Nat) (guardWork : Nat) (accepts : Bool)
    (body fallback : SourceExpr) (xs : List Post) (k : Nat) : Nat :=
  guardWork + if accepts then operationCost sortWork body xs k
              else operationCost sortWork fallback xs k

theorem prefix_policy_minimum (sortWork : List Post → Nat) (guardWork : Nat)
    (accepts : Bool) (e fallback : SourceExpr) (xs : List Post) (k : Nat)
    (hf : freshResult e) (he : accepts = true → evalSource e xs k = xs.take k) :
    policyCost sortWork guardWork accepts (.take .input) fallback xs k ≤
      policyCost sortWork guardWork accepts e fallback xs k := by
  cases accepts with
  | false => exact Nat.le_refl _
  | true =>
    simp only [policyCost, Bool.true_eq, ↓reduceIte]
    exact Nat.add_le_add_left (prefix_minimum sortWork e xs k hf (he rfl)) guardWork

end TruthQuotient
