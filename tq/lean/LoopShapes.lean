import Std

/-!
Generic loop shapes for `tq`: search, map/filter and fold.

Each definition transliterates one Python loop shape as a state machine: a
`List.foldl` over an explicit state, with early exit carried in the state.
Each theorem proves, once and for every list and every body, that the machine
computes a standard list function. The body expressions (`f`, `p`, `g`) are
arbitrary Lean functions here; matching them to Python expressions is the
recognizer's job (`tq/loop_shapes.py`), and is trusted. The theorems say
nothing about bodies with effects, exceptions or non-termination: the
recognizer accepts only bodies it can model as functions.

| Python | Model | Theorem |
|---|---|---|
| `acc = []` / `for x in xs:` / `acc.append(f(x))` | `mapLoop` | `mapLoop_eq` : `xs.map f` |
| `... if p(x): acc.append(f(x))` | `filterLoop` | `filterLoop_eq` : `(xs.filter p).map f` |
| `n = 0` / `for x in xs:` / `if p(x): n += 1` | `countLoop` | `countLoop_eq` : `(xs.filter p).length` |
| `t = 0` / `for x in xs:` / `t += f(x)` | `sumLoop` | `sumLoop_eq` : `(xs.map f).sum` |
| `a = init` / `for x in xs:` / `a = g(a, x)` | `foldLoop` | `foldLoop_eq` : `xs.foldl g init` |
| `for x in xs:` / `if p(x): return f(x)` / `return d` | `searchLoop` | `searchLoop_eq` : `((xs.find? p).map f).getD d` |
| `for x in xs:` / `if p(x): return True` / `return False` | `anyLoop` | `anyLoop_eq` : `xs.any p` |
| `for x in xs:` / `if not p(x): return False` / `return True` | `allLoop` | `allLoop_eq` : `xs.all p` |
-/

namespace TruthQuotient.LoopShapes

/-! ## Map and filter -/

def mapStep (f : α → β) (acc : List β) (x : α) : List β := acc ++ [f x]

def mapLoop (f : α → β) (xs : List α) : List β := xs.foldl (mapStep f) []

theorem mapLoop_inv (f : α → β) (xs : List α) (acc : List β) :
    xs.foldl (mapStep f) acc = acc ++ xs.map f := by
  induction xs generalizing acc with
  | nil => simp
  | cons x xs ih => simp [List.foldl, mapStep, ih]

theorem mapLoop_eq (f : α → β) (xs : List α) : mapLoop f xs = xs.map f := by
  simpa [mapLoop] using mapLoop_inv f xs []

def filterStep (p : α → Bool) (f : α → β) (acc : List β) (x : α) : List β :=
  if p x then acc ++ [f x] else acc

def filterLoop (p : α → Bool) (f : α → β) (xs : List α) : List β := xs.foldl (filterStep p f) []

theorem filterLoop_inv (p : α → Bool) (f : α → β) (xs : List α) (acc : List β) :
    xs.foldl (filterStep p f) acc = acc ++ (xs.filter p).map f := by
  induction xs generalizing acc with
  | nil => simp
  | cons x xs ih =>
    by_cases hp : p x
    · simp [List.foldl, filterStep, hp, ih, List.filter_cons]
    · simp [List.foldl, filterStep, hp, ih, List.filter_cons]

theorem filterLoop_eq (p : α → Bool) (f : α → β) (xs : List α) :
    filterLoop p f xs = (xs.filter p).map f := by
  simpa [filterLoop] using filterLoop_inv p f xs []

/-! ## Folds -/

def countStep (p : α → Bool) (n : Nat) (x : α) : Nat := if p x then n + 1 else n

def countLoop (p : α → Bool) (xs : List α) : Nat := xs.foldl (countStep p) 0

theorem countLoop_inv (p : α → Bool) (xs : List α) (n : Nat) :
    xs.foldl (countStep p) n = n + (xs.filter p).length := by
  induction xs generalizing n with
  | nil => simp
  | cons x xs ih =>
    by_cases hp : p x
    · simp [List.foldl, countStep, hp, ih, List.filter_cons]; omega
    · simp [List.foldl, countStep, hp, ih, List.filter_cons]

theorem countLoop_eq (p : α → Bool) (xs : List α) : countLoop p xs = (xs.filter p).length := by
  simpa [countLoop] using countLoop_inv p xs 0

/-- Python integers are unbounded, so the sum is over `Int`. -/
def sumStep (f : α → Int) (t : Int) (x : α) : Int := t + f x

def sumLoop (f : α → Int) (xs : List α) : Int := xs.foldl (sumStep f) 0

theorem sumLoop_inv (f : α → Int) (xs : List α) (t : Int) :
    xs.foldl (sumStep f) t = t + (xs.map f).sum := by
  induction xs generalizing t with
  | nil => simp
  | cons x xs ih => simp [List.foldl, sumStep, ih]; omega

theorem sumLoop_eq (f : α → Int) (xs : List α) : sumLoop f xs = (xs.map f).sum := by
  simpa [sumLoop] using sumLoop_inv f xs 0

/-- The general fold: `a = g(a, x)`. The model is `List.foldl` itself; the
theorem records that the Python shape is exactly a left fold. -/
def foldLoop (g : β → α → β) (init : β) (xs : List α) : β := xs.foldl g init

theorem foldLoop_eq (g : β → α → β) (init : β) (xs : List α) : foldLoop g init xs = xs.foldl g init := rfl

/-! ## Search with early exit

State: `none` while searching, `some r` once a `return r` has fired. Once set,
the state never changes, which models leaving the loop. -/

def searchStep (p : α → Bool) (f : α → β) (s : Option β) (x : α) : Option β :=
  match s with
  | some r => some r
  | none => if p x then some (f x) else none

def searchLoop (p : α → Bool) (f : α → β) (d : β) (xs : List α) : β :=
  (xs.foldl (searchStep p f) none).getD d

theorem searchStep_stopped (p : α → Bool) (f : α → β) (xs : List α) (r : β) :
    xs.foldl (searchStep p f) (some r) = some r := by
  induction xs with
  | nil => rfl
  | cons x xs ih => simpa [List.foldl, searchStep] using ih

theorem searchLoop_inv (p : α → Bool) (f : α → β) (xs : List α) :
    xs.foldl (searchStep p f) none = (xs.find? p).map f := by
  induction xs with
  | nil => rfl
  | cons x xs ih =>
    by_cases hp : p x
    · simp [List.foldl, searchStep, hp, searchStep_stopped, List.find?_cons]
    · simp [List.foldl, searchStep, hp, ih, List.find?_cons]

theorem searchLoop_eq (p : α → Bool) (f : α → β) (d : β) (xs : List α) :
    searchLoop p f d xs = ((xs.find? p).map f).getD d := by
  simp [searchLoop, searchLoop_inv]

def anyLoop (p : α → Bool) (xs : List α) : Bool := searchLoop p (fun _ => true) false xs

theorem anyLoop_eq (p : α → Bool) (xs : List α) : anyLoop p xs = xs.any p := by
  unfold anyLoop
  rw [searchLoop_eq]
  induction xs with
  | nil => rfl
  | cons x xs ih => by_cases hp : p x <;> simp_all [List.find?_cons]

def allLoop (p : α → Bool) (xs : List α) : Bool := searchLoop (fun x => !p x) (fun _ => false) true xs

theorem allLoop_eq (p : α → Bool) (xs : List α) : allLoop p xs = xs.all p := by
  unfold allLoop
  rw [searchLoop_eq]
  induction xs with
  | nil => rfl
  | cons x xs ih => by_cases hp : p x <;> simp_all [List.find?_cons]

end TruthQuotient.LoopShapes

#print axioms TruthQuotient.LoopShapes.mapLoop_eq
#print axioms TruthQuotient.LoopShapes.filterLoop_eq
#print axioms TruthQuotient.LoopShapes.countLoop_eq
#print axioms TruthQuotient.LoopShapes.sumLoop_eq
#print axioms TruthQuotient.LoopShapes.foldLoop_eq
#print axioms TruthQuotient.LoopShapes.searchLoop_eq
#print axioms TruthQuotient.LoopShapes.anyLoop_eq
#print axioms TruthQuotient.LoopShapes.allLoop_eq
