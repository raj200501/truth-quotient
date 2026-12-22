import Std

/-!
Dict and set building loops for `tq`.

A Python `dict` is modeled as a list of (key, value) pairs in insertion order.
Writing a key that is present replaces its value in place; writing a new key
appends it. That is CPython's behaviour for `d[k] = v` (dicts keep insertion
order, and overwriting does not move a key). A `set` is a list without
duplicates; its order is not modeled. Keys need decidable equality, which
stands for Python's `__eq__`/`__hash__` being consistent: an assumption the
recognizer lists.

| Python | Model | Theorem |
|---|---|---|
| `d = {}` / `for x in xs:` / `d[k(x)] = v(x)` | `dictLoop` | `dictLoop_lookup`: the value of the last x with that key |
| the same, keys | `dictLoop` | `dictLoop_mem_keys`: a key is present iff some x has it |
| `s = set()` / `for x in xs:` / `s.add(f(x))` | `setLoop` | `setLoop_mem`: y is in s iff some x has f(x) = y; `setLoop_nodup` |
| `d = {}` / `for x in xs:` / `d.setdefault(k(x), []).append(v(x))` | `groupLoop` | `groupLoop_lookup`: the values of all x with that key, in order |
| any of these under `if p(x):` | the same over `xs.filter p` | `foldl_guard` |
-/

namespace TruthQuotient.DictShapes

variable {α κ ν : Type} [DecidableEq κ]

/-! ## Guards

A loop body under `if p(x):` is the same loop over the items that pass `p`, so
each theorem below also covers its filtered form, applied to `xs.filter p`. -/

theorem foldl_guard {σ : Type} (p : α → Bool) (g : σ → α → σ) (s : σ) (xs : List α) :
    xs.foldl (fun s x => if p x then g s x else s) s = (xs.filter p).foldl g s := by
  induction xs generalizing s with
  | nil => rfl
  | cons x xs ih => by_cases hp : p x <;> simp [List.filter_cons, hp, ih]

/-! ## The dict model -/

def lookup (m : List (κ × ν)) (k : κ) : Option ν := (m.find? (fun p => p.1 = k)).map (·.2)

def insert (m : List (κ × ν)) (k : κ) (v : ν) : List (κ × ν) :=
  if m.any (fun p => p.1 = k) then m.map (fun p => if p.1 = k then (k, v) else p) else m ++ [(k, v)]

theorem find?_map_replace (m : List (κ × ν)) (k k' : κ) (v : ν) (h : k' ≠ k) :
    (m.map (fun p => if p.1 = k then (k, v) else p)).find? (fun p => p.1 = k') = m.find? (fun p => p.1 = k') := by
  induction m with
  | nil => rfl
  | cons p m ih =>
    by_cases hp : p.1 = k
    · have : ¬ p.1 = k' := by rw [hp]; exact fun e => h e.symm
      simp [List.find?_cons, hp, h.symm, this, ih]
    · by_cases hq : p.1 = k' <;> simp [List.find?_cons, hp, hq, h, ih]

theorem lookup_insert (m : List (κ × ν)) (k k' : κ) (v : ν) :
    lookup (insert m k v) k' = if k' = k then some v else lookup m k' := by
  unfold lookup insert
  by_cases hk : k' = k
  · subst hk
    by_cases hany : m.any (fun p => p.1 = k')
    · simp only [hany, if_true]
      obtain ⟨p, hp, hpk⟩ := List.any_eq_true.mp hany
      induction m with
      | nil => simp at hp
      | cons q m ih =>
        by_cases hq : q.1 = k'
        · simp [List.find?_cons, hq]
        · have hp' : p ∈ m := by
            rcases List.mem_cons.mp hp with rfl | h
            · exact absurd (by simpa using hpk) hq
            · exact h
          have hany' : m.any (fun p => p.1 = k') = true := List.any_eq_true.mpr ⟨p, hp', hpk⟩
          simpa [List.find?_cons, hq] using ih hany' hp'
    · simp only [hany, if_false, Bool.false_eq_true]
      have hall : ∀ p ∈ m, ¬ p.1 = k' := by
        intro p hp e; exact hany (List.any_eq_true.mpr ⟨p, hp, by simp [e]⟩)
      have : m.find? (fun p => p.1 = k') = none :=
        List.find?_eq_none.mpr (fun p hp => by simpa using hall p hp)
      simp [List.find?_append, this]
  · simp only [hk, if_false]
    by_cases hany : m.any (fun p => p.1 = k)
    · simp [hany, find?_map_replace m k k' v hk]
    · have hk' : ¬ k = k' := fun e => hk e.symm
      simp [hany, List.find?_append, hk, hk']

/-! ## Dict built by `d[k(x)] = v(x)` -/

def dictLoop (key : α → κ) (val : α → ν) (xs : List α) : List (κ × ν) :=
  xs.foldl (fun m x => insert m (key x) (val x)) []

theorem dictLoop_inv (key : α → κ) (val : α → ν) (xs : List α) (m : List (κ × ν)) (k : κ) :
    lookup (xs.foldl (fun m x => insert m (key x) (val x)) m) k =
      match xs.reverse.find? (fun x => key x = k) with
      | some x => some (val x)
      | none => lookup m k := by
  induction xs generalizing m with
  | nil => rfl
  | cons x xs ih =>
    rw [List.foldl_cons, ih, List.reverse_cons, List.find?_append]
    cases hf : xs.reverse.find? (fun x => key x = k) with
    | some y => rfl
    | none =>
      by_cases hx : key x = k
      · simp [List.find?_cons, hx, lookup_insert]
      · have : k ≠ key x := fun e => hx e.symm
        simp [List.find?_cons, hx, lookup_insert, this]

/-- The value at key `k` is that of the last item whose key is `k`. -/
theorem dictLoop_lookup (key : α → κ) (val : α → ν) (xs : List α) (k : κ) :
    lookup (dictLoop key val xs) k = (xs.reverse.find? (fun x => key x = k)).map val := by
  unfold dictLoop
  rw [dictLoop_inv]
  cases xs.reverse.find? (fun x => key x = k) <;> rfl

/-- A key is present exactly when some item has it. -/
theorem dictLoop_mem_keys (key : α → κ) (val : α → ν) (xs : List α) (k : κ) :
    (lookup (dictLoop key val xs) k).isSome ↔ ∃ x ∈ xs, key x = k := by
  rw [dictLoop_lookup]
  constructor
  · intro h
    cases hf : xs.reverse.find? (fun x => key x = k) with
    | none => simp [hf] at h
    | some x => exact ⟨x, List.mem_reverse.mp (List.mem_of_find?_eq_some hf), by simpa using List.find?_some hf⟩
  · rintro ⟨x, hx, hk⟩
    cases h : xs.reverse.find? (fun x => key x = k) with
    | some y => simp
    | none =>
      rw [List.find?_eq_none] at h
      exact absurd hk (by simpa using h x (List.mem_reverse.mpr hx))

/-! ## Set built by `s.add(f(x))` -/

def setInsert (s : List κ) (y : κ) : List κ := if y ∈ s then s else s ++ [y]

def setLoop (f : α → κ) (xs : List α) : List κ := xs.foldl (fun s x => setInsert s (f x)) []

theorem setLoop_inv (f : α → κ) (xs : List α) (s : List κ) (y : κ) :
    y ∈ xs.foldl (fun s x => setInsert s (f x)) s ↔ y ∈ s ∨ ∃ x ∈ xs, f x = y := by
  induction xs generalizing s with
  | nil => simp
  | cons x xs ih =>
    rw [List.foldl_cons, ih]
    unfold setInsert
    by_cases hx : f x ∈ s
    · simp only [hx, if_true]
      constructor
      · rintro (h | ⟨z, hz, e⟩)
        · exact Or.inl h
        · exact Or.inr ⟨z, List.mem_cons_of_mem _ hz, e⟩
      · rintro (h | ⟨z, hz, e⟩)
        · exact Or.inl h
        · rcases List.mem_cons.mp hz with rfl | hz
          · exact Or.inl (e ▸ hx)
          · exact Or.inr ⟨z, hz, e⟩
    · simp only [hx, if_false, List.mem_append, List.mem_singleton]
      constructor
      · rintro ((h | h) | ⟨z, hz, e⟩)
        · exact Or.inl h
        · exact Or.inr ⟨x, List.mem_cons_self .., h.symm⟩
        · exact Or.inr ⟨z, List.mem_cons_of_mem _ hz, e⟩
      · rintro (h | ⟨z, hz, e⟩)
        · exact Or.inl (Or.inl h)
        · rcases List.mem_cons.mp hz with rfl | hz
          · exact Or.inl (Or.inr e.symm)
          · exact Or.inr ⟨z, hz, e⟩

theorem setLoop_mem (f : α → κ) (xs : List α) (y : κ) : y ∈ setLoop f xs ↔ ∃ x ∈ xs, f x = y := by
  unfold setLoop; rw [setLoop_inv]; simp

theorem setLoop_nodup_inv (f : α → κ) (xs : List α) (s : List κ) (h : s.Nodup) :
    (xs.foldl (fun s x => setInsert s (f x)) s).Nodup := by
  induction xs generalizing s with
  | nil => exact h
  | cons x xs ih =>
    apply ih
    unfold setInsert
    by_cases hx : f x ∈ s
    · simpa [hx] using h
    · simp only [hx, if_false]
      exact List.pairwise_append.mpr ⟨h, List.pairwise_singleton _ _, fun a ha b hb => by
        simp only [List.mem_singleton] at hb
        subst hb
        exact fun e => hx (e ▸ ha)⟩

theorem setLoop_nodup (f : α → κ) (xs : List α) : (setLoop f xs).Nodup :=
  setLoop_nodup_inv f xs [] List.nodup_nil

/-! ## Group by: `d.setdefault(k(x), []).append(v(x))` -/

def groupInsert (m : List (κ × List ν)) (k : κ) (v : ν) : List (κ × List ν) :=
  match lookup m k with
  | some vs => insert m k (vs ++ [v])
  | none => insert m k [v]

def groupLoop (key : α → κ) (val : α → ν) (xs : List α) : List (κ × List ν) :=
  xs.foldl (fun m x => groupInsert m (key x) (val x)) []

/-- Appending a group's values to what a key held: `none` with no values stays `none`. -/
def extendGroup : Option (List ν) → List ν → Option (List ν)
  | none, [] => none
  | none, vs => some vs
  | some ws, vs => some (ws ++ vs)

theorem extendGroup_none (vs : List ν) : extendGroup none vs = if vs.isEmpty then none else some vs := by
  cases vs <;> rfl

theorem groupLoop_inv (key : α → κ) (val : α → ν) (xs : List α) (m : List (κ × List ν)) (k : κ) :
    lookup (xs.foldl (fun m x => groupInsert m (key x) (val x)) m) k =
      extendGroup (lookup m k) ((xs.filter (fun x => key x = k)).map val) := by
  induction xs generalizing m with
  | nil =>
    simp only [List.foldl_nil, List.filter_nil, List.map_nil]
    cases lookup m k <;> simp [extendGroup]
  | cons x xs ih =>
    rw [List.foldl_cons, ih]
    by_cases hx : key x = k
    · subst hx
      unfold groupInsert
      cases hl : lookup m (key x) with
      | none => simp [lookup_insert, List.filter_cons, extendGroup]
      | some ws => simp [lookup_insert, List.filter_cons, extendGroup]
    · have hk : k ≠ key x := fun e => hx e.symm
      unfold groupInsert
      cases lookup m (key x) <;> simp [lookup_insert, hk, hx, List.filter_cons]

/-- The values at key `k` are those of every item whose key is `k`, in order. -/
theorem groupLoop_lookup (key : α → κ) (val : α → ν) (xs : List α) (k : κ) :
    lookup (groupLoop key val xs) k =
      if ∃ x ∈ xs, key x = k then some ((xs.filter (fun x => key x = k)).map val) else none := by
  unfold groupLoop
  rw [groupLoop_inv]
  have hnil : lookup ([] : List (κ × List ν)) k = none := rfl
  rw [hnil, extendGroup_none]
  by_cases h : ∃ x ∈ xs, key x = k
  · have hne : (xs.filter (fun x => key x = k)).map val ≠ [] := by
      obtain ⟨x, hx, hk⟩ := h
      intro e
      have hm : x ∈ xs.filter (fun x => key x = k) := List.mem_filter.mpr ⟨hx, by simpa using hk⟩
      have : val x ∈ (xs.filter (fun x => key x = k)).map val := List.mem_map_of_mem hm
      rw [e] at this; simp at this
    simp [h, List.isEmpty_iff, hne]
  · have hnone : (xs.filter (fun x => key x = k)).map val = [] := by
      simp only [List.map_eq_nil_iff, List.filter_eq_nil_iff]
      intro x hx hk; exact h ⟨x, hx, by simpa using hk⟩
    simp [h, hnone]

end TruthQuotient.DictShapes

#print axioms TruthQuotient.DictShapes.foldl_guard
#print axioms TruthQuotient.DictShapes.lookup_insert
#print axioms TruthQuotient.DictShapes.dictLoop_lookup
#print axioms TruthQuotient.DictShapes.dictLoop_mem_keys
#print axioms TruthQuotient.DictShapes.setLoop_mem
#print axioms TruthQuotient.DictShapes.setLoop_nodup
#print axioms TruthQuotient.DictShapes.groupLoop_lookup
