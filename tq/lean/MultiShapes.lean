import Std

/-!
Loops that update more than one thing per item.

| Python | Theorem |
|---|---|
| two accumulators that do not read each other, `a = g(a, x)` and `b = h(b, x)` | `foldl_prod`: the pair of the two separate loops |
| `out = []` / `for x in xs:` / `out.extend(g(x))`, or several appends per item | `flatLoop_eq`: `xs.flatMap g` |
| `seen = set(); out = []` / `for x in xs:` / `if k(x) not in seen: seen.add(k(x)); out.append(x)` | `dedupLoop_out`, `dedup_sublist`, `dedup_nodup`, `dedup_covers` |

The deduplication theorems say: `out` is a sublist of `xs` (same order), no two
items in it share a key, and every key of `xs` is the key of an item in it.
Python's `seen` is a set; it is modeled as the list of keys of `out`, which has
the same members.
-/

namespace TruthQuotient.MultiShapes

/-! ## Two accumulators -/

theorem foldl_prod {α σ τ : Type} (f : σ → α → σ) (g : τ → α → τ) (a : σ) (b : τ) (xs : List α) :
    xs.foldl (fun st x => (f st.1 x, g st.2 x)) (a, b) = (xs.foldl f a, xs.foldl g b) := by
  induction xs generalizing a b with
  | nil => rfl
  | cons x xs ih => exact ih (f a x) (g b x)

/-! ## Flat map -/

def flatLoop {α β : Type} (g : α → List β) (xs : List α) : List β := xs.foldl (fun acc x => acc ++ g x) []

theorem flatLoop_inv {α β : Type} (g : α → List β) (xs : List α) (acc : List β) :
    xs.foldl (fun acc x => acc ++ g x) acc = acc ++ xs.flatMap g := by
  induction xs generalizing acc with
  | nil => simp
  | cons x xs ih => simp [List.foldl_cons, ih, List.flatMap_cons, List.append_assoc]

theorem flatLoop_eq {α β : Type} (g : α → List β) (xs : List α) : flatLoop g xs = xs.flatMap g := by
  simpa [flatLoop] using flatLoop_inv g xs []

/-! ## Deduplication -/

variable {α κ : Type} [DecidableEq κ]

def dedupStep (key : α → κ) (st : List κ × List α) (x : α) : List κ × List α :=
  if key x ∈ st.1 then st else (st.1 ++ [key x], st.2 ++ [x])

/-- What the loop keeps, starting from the items `out` already holds. -/
def dedupR (key : α → κ) : List α → List α → List α
  | out, [] => out
  | out, x :: xs => if key x ∈ out.map key then dedupR key out xs else dedupR key (out ++ [x]) xs

def dedupLoop (key : α → κ) (xs : List α) : List κ × List α := xs.foldl (dedupStep key) ([], [])

theorem dedupLoop_inv (key : α → κ) (xs out : List α) :
    xs.foldl (dedupStep key) (out.map key, out) = ((dedupR key out xs).map key, dedupR key out xs) := by
  induction xs generalizing out with
  | nil => rfl
  | cons x xs ih =>
    rw [List.foldl_cons]
    by_cases h : key x ∈ out.map key
    · simp only [dedupStep, h, if_true, dedupR]; exact ih out
    · simp only [dedupStep, h, if_false, dedupR]
      have : out.map key ++ [key x] = (out ++ [x]).map key := by simp
      rw [this]; exact ih (out ++ [x])

/-- The loop's `out` is `dedupR key [] xs`, and its `seen` holds exactly their keys. -/
theorem dedupLoop_out (key : α → κ) (xs : List α) :
    dedupLoop key xs = ((dedupR key [] xs).map key, dedupR key [] xs) := by
  simpa [dedupLoop] using dedupLoop_inv key xs []

theorem dedupR_extends (key : α → κ) (xs out : List α) :
    ∃ ys, dedupR key out xs = out ++ ys ∧ ys.Sublist xs := by
  induction xs generalizing out with
  | nil => exact ⟨[], by simp [dedupR], List.Sublist.slnil⟩
  | cons x xs ih =>
    by_cases h : key x ∈ out.map key
    · obtain ⟨ys, e, s⟩ := ih out
      exact ⟨ys, by simp [dedupR, h, e], s.cons x⟩
    · obtain ⟨ys, e, s⟩ := ih (out ++ [x])
      exact ⟨x :: ys, by simp [dedupR, h, e], s.cons₂ x⟩

/-- `out` keeps the items of `xs` in their order. -/
theorem dedup_sublist (key : α → κ) (xs : List α) : (dedupR key [] xs).Sublist xs := by
  obtain ⟨ys, e, s⟩ := dedupR_extends key xs []
  simpa [e] using s

theorem dedupR_nodup (key : α → κ) (xs out : List α) (h : (out.map key).Nodup) :
    ((dedupR key out xs).map key).Nodup := by
  induction xs generalizing out with
  | nil => simpa [dedupR] using h
  | cons x xs ih =>
    by_cases hx : key x ∈ out.map key
    · simpa [dedupR, hx] using ih out h
    · simp only [dedupR, hx, if_false]
      apply ih
      rw [List.map_append]
      exact List.pairwise_append.mpr ⟨h, List.pairwise_singleton _ _, fun a ha b hb => by
        simp only [List.map_cons, List.map_nil, List.mem_singleton] at hb
        subst hb
        exact fun e => hx (e ▸ ha)⟩

/-- No two items of `out` share a key. -/
theorem dedup_nodup (key : α → κ) (xs : List α) : ((dedupR key [] xs).map key).Nodup :=
  dedupR_nodup key xs [] List.nodup_nil

theorem dedupR_covers (key : α → κ) (xs out : List α) :
    ∀ x ∈ out ++ xs, key x ∈ (dedupR key out xs).map key := by
  induction xs generalizing out with
  | nil => intro x hx; simp [dedupR] at hx ⊢; exact ⟨x, hx, rfl⟩
  | cons y xs ih =>
    intro x hx
    by_cases hy : key y ∈ out.map key
    · simp only [dedupR, hy, if_true]
      rcases List.mem_append.mp hx with h | h
      · exact ih out x (List.mem_append_left _ h)
      · rcases List.mem_cons.mp h with rfl | h
        · obtain ⟨z, hz, e⟩ := List.mem_map.mp hy
          exact e ▸ ih out z (List.mem_append_left _ hz)
        · exact ih out x (List.mem_append_right _ h)
    · simp only [dedupR, hy, if_false]
      apply ih (out ++ [y])
      rcases List.mem_append.mp hx with h | h
      · simp [h]
      · rcases List.mem_cons.mp h with rfl | h
        · simp
        · simp [h]

/-- Every key of `xs` is the key of some item of `out`. -/
theorem dedup_covers (key : α → κ) (xs : List α) :
    ∀ x ∈ xs, ∃ y ∈ dedupR key [] xs, key y = key x := by
  intro x hx
  obtain ⟨y, hy, e⟩ := List.mem_map.mp (dedupR_covers key xs [] x (by simpa using hx))
  exact ⟨y, hy, e⟩

end TruthQuotient.MultiShapes

#print axioms TruthQuotient.MultiShapes.foldl_prod
#print axioms TruthQuotient.MultiShapes.flatLoop_eq
#print axioms TruthQuotient.MultiShapes.dedupLoop_out
#print axioms TruthQuotient.MultiShapes.dedup_sublist
#print axioms TruthQuotient.MultiShapes.dedup_nodup
#print axioms TruthQuotient.MultiShapes.dedup_covers
