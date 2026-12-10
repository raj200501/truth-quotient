import Lean
import Std

namespace TruthQuotient

structure Post where
  score : Int
  id : Nat
  deriving DecidableEq, Repr

def Before (a b : Post) : Prop :=
  a.score > b.score ∨ (a.score = b.score ∧ a.id ≤ b.id)

instance (a b : Post) : Decidable (Before a b) := inferInstanceAs (Decidable (_ ∨ _))

def before (a b : Post) : Bool := decide (Before a b)

theorem before_refl (a : Post) : Before a a := by simp [Before]

theorem before_trans (a b c : Post) (hab : Before a b) (hbc : Before b c) : Before a c := by
  unfold Before at *
  omega

theorem before_antisymm (a b : Post) (hab : Before a b) (hba : Before b a) : a = b := by
  cases a with
  | mk sa ia =>
    cases b with
    | mk sb ib =>
      simp only [Before] at hab hba
      have hs : sa = sb := by omega
      have hi : ia = ib := by omega
      simp [hs, hi]

theorem bool_trans (a b c : Post) (hab : before a b = true) (hbc : before b c = true) :
    before a c = true := by
  simpa [before] using before_trans a b c (by simpa [before] using hab) (by simpa [before] using hbc)

theorem bool_total (a b : Post) : (before a b || before b a) = true := by
  simp only [before, Bool.or_eq_true, decide_eq_true_eq]
  unfold Before
  omega

def sort (xs : List Post) : List Post := xs.mergeSort before

theorem sort_sorted (xs : List Post) : (sort xs).Pairwise Before := by
  have h := List.sorted_mergeSort bool_trans bool_total xs
  exact h.imp (by intro a b h; simpa [before] using h)

theorem sort_perm (xs : List Post) : (sort xs).Perm xs := List.mergeSort_perm xs before

theorem sort_identity (xs : List Post) (h : xs.Pairwise Before) : sort xs = xs := by
  apply List.mergeSort_of_sorted
  exact h.imp (by intro a b h; simpa [before] using h)

theorem sort_length (xs : List Post) : (sort xs).length = xs.length := (sort_perm xs).length_eq

def Separated (p t : List Post) : Prop := ∀ a ∈ p, ∀ b ∈ t, Before a b

theorem sort_append_of_separated (p t : List Post) (h : Separated p t) :
    sort (p ++ t) = sort p ++ sort t := by
  apply List.Perm.eq_of_sorted (le := Before)
  · intro a b _ _ hab hba
    exact before_antisymm a b hab hba
  · exact sort_sorted (p ++ t)
  · apply List.pairwise_append.mpr
    refine ⟨sort_sorted p, sort_sorted t, ?_⟩
    intro a ha b hb
    have hp : a ∈ p := (sort_perm p).mem_iff.mp ha
    have ht : b ∈ t := (sort_perm t).mem_iff.mp hb
    exact h a hp b ht
  · exact (sort_perm (p ++ t)).trans ((sort_perm p).append (sort_perm t)).symm

def sortedCheck : List Post → Bool
  | [] => true
  | [_] => true
  | a :: b :: rest => before a b && sortedCheck (b :: rest)

theorem sortedCheck_sound (xs : List Post) (h : sortedCheck xs = true) : xs.Pairwise Before := by
  induction xs with
  | nil => exact .nil
  | cons a xs ih =>
    cases xs with
    | nil => simp
    | cons b rest =>
      simp only [sortedCheck, Bool.and_eq_true] at h
      have ht := ih h.2
      apply List.Pairwise.cons
      · intro x hx
        rcases List.mem_cons.mp hx with rfl | hx
        · simpa [before] using h.1
        · exact before_trans a b x (by simpa [before] using h.1) (List.rel_of_pairwise_cons ht hx)
      · exact ht

theorem sortedCheck_complete (xs : List Post) (h : xs.Pairwise Before) : sortedCheck xs = true := by
  induction xs with
  | nil => rfl
  | cons a xs ih =>
    cases xs with
    | nil => rfl
    | cons b rest =>
      simp only [sortedCheck, Bool.and_eq_true]
      exact ⟨by simpa [before] using List.rel_of_pairwise_cons h (List.mem_cons_self ..), ih h.tail⟩

def boundaryCheck (p t : List Post) : Bool :=
  match p.getLast? with
  | none => true
  | some last => t.all (before last)

theorem sorted_before_last (p : List Post) (last : Post) (h : p.Pairwise Before)
    (hl : p.getLast? = some last) : ∀ a ∈ p, Before a last := by
  induction p with
  | nil => simp at hl
  | cons x xs ih =>
    cases xs with
    | nil =>
      simp at hl
      subst last
      simpa using before_refl x
    | cons y ys =>
      have hl' : (y :: ys).getLast? = some last := by simpa using hl
      intro a ha
      rcases List.mem_cons.mp ha with rfl | ha
      · exact List.rel_of_pairwise_cons h (List.mem_of_getLast? hl')
      · exact ih h.tail hl' a ha

theorem boundary_sound (p t : List Post) (hs : p.Pairwise Before)
    (hb : boundaryCheck p t = true) : Separated p t := by
  unfold boundaryCheck at hb
  cases hl : p.getLast? with
  | none =>
    have hp : p = [] := List.getLast?_eq_none_iff.mp hl
    simp [Separated, hp]
  | some last =>
    rw [hl] at hb
    intro a ha b hbmem
    have hlast : Before last b := by simpa [before] using (List.all_eq_true.mp hb b hbmem)
    exact before_trans a last b (sorted_before_last p last hs hl a ha) hlast

theorem boundary_complete (p t : List Post) (h : Separated p t) : boundaryCheck p t = true := by
  unfold boundaryCheck
  cases hl : p.getLast? with
  | none => rfl
  | some last =>
    apply List.all_eq_true.mpr
    intro b hb
    simpa [before] using h last (List.mem_of_getLast? hl) b hb

def guardA (xs : List Post) (_k : Nat) : Bool := sortedCheck xs
def prefixSorted (xs : List Post) (k : Nat) : Bool := sortedCheck (xs.take k)
def prefixOutranksTail (xs : List Post) (k : Nat) : Bool := boundaryCheck (xs.take k) (xs.drop k)
def guardB (xs : List Post) (k : Nat) : Bool := prefixSorted xs k && prefixOutranksTail xs k

def dominates (xs : List Post) (k : Nat) : Bool :=
  boundaryCheck (sort (xs.take k)) (xs.drop k)

theorem guardA_facts (xs : List Post) (k : Nat) (h : guardA xs k = true) :
    (xs.take k).Pairwise Before ∧ Separated (xs.take k) (xs.drop k) := by
  have hs := sortedCheck_sound xs h
  refine ⟨hs.take, ?_⟩
  intro a ha b hb
  exact hs.rel_of_mem_take_of_mem_drop ha hb

theorem guardB_facts (xs : List Post) (k : Nat) (h : guardB xs k = true) :
    (xs.take k).Pairwise Before ∧ Separated (xs.take k) (xs.drop k) := by
  have hh : prefixSorted xs k = true ∧ prefixOutranksTail xs k = true := by
    simpa only [guardB, Bool.and_eq_true] using h
  have hs := sortedCheck_sound (xs.take k) hh.1
  exact ⟨hs, boundary_sound _ _ hs hh.2⟩

theorem A_implies_B (xs : List Post) (k : Nat) (h : guardA xs k = true) : guardB xs k = true := by
  have facts := guardA_facts xs k h
  simp only [guardB, Bool.and_eq_true]
  exact ⟨sortedCheck_complete _ facts.1, boundary_complete _ _ facts.2⟩

theorem dominates_facts (xs : List Post) (k : Nat) (h : dominates xs k = true) :
    Separated (xs.take k) (xs.drop k) := by
  have hs := boundary_sound (sort (xs.take k)) (xs.drop k) (sort_sorted _) h
  intro a ha b hb
  exact hs a ((sort_perm _).mem_iff.mpr ha) b hb

theorem take_sorted_partition (xs : List Post) (k : Nat) :
    (sort (xs.take k) ++ sort (xs.drop k)).take k = sort (xs.take k) := by
  by_cases hk : k ≤ xs.length
  · have hp : (sort (xs.take k)).length = k := by simp [sort_length, List.length_take, Nat.min_eq_left hk]
    exact List.take_left' hp
  · have hk' : xs.length ≤ k := by omega
    rw [List.take_of_length_le hk', List.drop_eq_nil_of_le hk']
    simp only [sort, List.mergeSort_nil, List.append_nil]
    exact List.take_of_length_le (by simpa only [List.length_mergeSort] using hk')

theorem topK_zero (xs : List Post) : (sort xs).take 0 = xs.take 0 := by simp

end TruthQuotient

namespace TruthQuotient

theorem cert_unconditional : (true) = true ∧
    (sort ([⟨(-1), 1⟩, ⟨(-1), 0⟩] : List Post)).take 1 ≠ sort (([⟨(-1), 1⟩, ⟨(-1), 0⟩] : List Post).take 1) := by
  simp [guardA, guardB, prefixSorted, prefixOutranksTail, dominates, boundaryCheck, sortedCheck, sort, List.mergeSort, List.merge, before, Before]

theorem cert_sorted (xs : List Post) (k : Nat)
    (h : (guardA xs k) = true) : (sort xs).take k = sort (xs.take k) := by
  have h_sorted : guardA xs k = true := by
    simp_all only [Bool.and_eq_true]
  have facts := guardA_facts xs k h_sorted
  have hs := facts.1
  have sep := facts.2
  have split : sort xs = sort (xs.take k) ++ sort (xs.drop k) := by
    calc
      sort xs = sort (xs.take k ++ xs.drop k) := by rw [List.take_append_drop]
      _ = sort (xs.take k) ++ sort (xs.drop k) := sort_append_of_separated _ _ sep
  calc
    (sort xs).take k = (sort (xs.take k) ++ sort (xs.drop k)).take k := congrArg (List.take k) split
    _ = sort (xs.take k) := take_sorted_partition xs k

theorem cert_prefixSorted : (prefixSorted ([⟨(-1), 1⟩, ⟨(-1), 0⟩]) 1) = true ∧
    (sort ([⟨(-1), 1⟩, ⟨(-1), 0⟩] : List Post)).take 1 ≠ sort (([⟨(-1), 1⟩, ⟨(-1), 0⟩] : List Post).take 1) := by
  simp [guardA, guardB, prefixSorted, prefixOutranksTail, dominates, boundaryCheck, sortedCheck, sort, List.mergeSort, List.merge, before, Before]

theorem cert_prefixOutranksTail : (prefixOutranksTail ([⟨(-1), 2⟩, ⟨(-1), 0⟩, ⟨(-1), 1⟩]) 2) = true ∧
    (sort ([⟨(-1), 2⟩, ⟨(-1), 0⟩, ⟨(-1), 1⟩] : List Post)).take 2 ≠ sort (([⟨(-1), 2⟩, ⟨(-1), 0⟩, ⟨(-1), 1⟩] : List Post).take 2) := by
  simp [guardA, guardB, prefixSorted, prefixOutranksTail, dominates, boundaryCheck, sortedCheck, sort, List.mergeSort, List.merge, before, Before]

theorem cert_dominates (xs : List Post) (k : Nat)
    (h : (dominates xs k) = true) : (sort xs).take k = sort (xs.take k) := by
  have h_dominates : dominates xs k = true := by
    simp_all only [Bool.and_eq_true]
  have sep := dominates_facts xs k h_dominates
  have split : sort xs = sort (xs.take k) ++ sort (xs.drop k) := by
    calc
      sort xs = sort (xs.take k ++ xs.drop k) := by rw [List.take_append_drop]
      _ = sort (xs.take k) ++ sort (xs.drop k) := sort_append_of_separated _ _ sep
  calc
    (sort xs).take k = (sort (xs.take k) ++ sort (xs.drop k)).take k := congrArg (List.take k) split
    _ = sort (xs.take k) := take_sorted_partition xs k

theorem cert_sorted_and_prefixSorted (xs : List Post) (k : Nat)
    (h : (guardA xs k && prefixSorted xs k) = true) : (sort xs).take k = sort (xs.take k) := by
  have h_sorted : guardA xs k = true := by
    simp_all only [Bool.and_eq_true]
  have h_prefixSorted : prefixSorted xs k = true := by
    simp_all only [Bool.and_eq_true]
  have facts := guardA_facts xs k h_sorted
  have hs := facts.1
  have sep := facts.2
  have split : sort xs = sort (xs.take k) ++ sort (xs.drop k) := by
    calc
      sort xs = sort (xs.take k ++ xs.drop k) := by rw [List.take_append_drop]
      _ = sort (xs.take k) ++ sort (xs.drop k) := sort_append_of_separated _ _ sep
  calc
    (sort xs).take k = (sort (xs.take k) ++ sort (xs.drop k)).take k := congrArg (List.take k) split
    _ = sort (xs.take k) := take_sorted_partition xs k

theorem cert_sorted_and_prefixOutranksTail (xs : List Post) (k : Nat)
    (h : (guardA xs k && prefixOutranksTail xs k) = true) : (sort xs).take k = sort (xs.take k) := by
  have h_sorted : guardA xs k = true := by
    simp_all only [Bool.and_eq_true]
  have h_prefixOutranksTail : prefixOutranksTail xs k = true := by
    simp_all only [Bool.and_eq_true]
  have facts := guardA_facts xs k h_sorted
  have hs := facts.1
  have sep := facts.2
  have split : sort xs = sort (xs.take k) ++ sort (xs.drop k) := by
    calc
      sort xs = sort (xs.take k ++ xs.drop k) := by rw [List.take_append_drop]
      _ = sort (xs.take k) ++ sort (xs.drop k) := sort_append_of_separated _ _ sep
  calc
    (sort xs).take k = (sort (xs.take k) ++ sort (xs.drop k)).take k := congrArg (List.take k) split
    _ = sort (xs.take k) := take_sorted_partition xs k

theorem cert_sorted_and_dominates (xs : List Post) (k : Nat)
    (h : (guardA xs k && dominates xs k) = true) : (sort xs).take k = sort (xs.take k) := by
  have h_sorted : guardA xs k = true := by
    simp_all only [Bool.and_eq_true]
  have h_dominates : dominates xs k = true := by
    simp_all only [Bool.and_eq_true]
  have facts := guardA_facts xs k h_sorted
  have hs := facts.1
  have sep := facts.2
  have split : sort xs = sort (xs.take k) ++ sort (xs.drop k) := by
    calc
      sort xs = sort (xs.take k ++ xs.drop k) := by rw [List.take_append_drop]
      _ = sort (xs.take k) ++ sort (xs.drop k) := sort_append_of_separated _ _ sep
  calc
    (sort xs).take k = (sort (xs.take k) ++ sort (xs.drop k)).take k := congrArg (List.take k) split
    _ = sort (xs.take k) := take_sorted_partition xs k

theorem cert_prefixSorted_and_prefixOutranksTail (xs : List Post) (k : Nat)
    (h : (prefixSorted xs k && prefixOutranksTail xs k) = true) : (sort xs).take k = sort (xs.take k) := by
  have h_prefixSorted : prefixSorted xs k = true := by
    simp_all only [Bool.and_eq_true]
  have h_prefixOutranksTail : prefixOutranksTail xs k = true := by
    simp_all only [Bool.and_eq_true]
  have facts := guardB_facts xs k (by simpa only [guardB, Bool.and_eq_true] using And.intro h_prefixSorted h_prefixOutranksTail)
  have hs := facts.1
  have sep := facts.2
  have split : sort xs = sort (xs.take k) ++ sort (xs.drop k) := by
    calc
      sort xs = sort (xs.take k ++ xs.drop k) := by rw [List.take_append_drop]
      _ = sort (xs.take k) ++ sort (xs.drop k) := sort_append_of_separated _ _ sep
  calc
    (sort xs).take k = (sort (xs.take k) ++ sort (xs.drop k)).take k := congrArg (List.take k) split
    _ = sort (xs.take k) := take_sorted_partition xs k

theorem cert_prefixSorted_and_dominates (xs : List Post) (k : Nat)
    (h : (prefixSorted xs k && dominates xs k) = true) : (sort xs).take k = sort (xs.take k) := by
  have h_prefixSorted : prefixSorted xs k = true := by
    simp_all only [Bool.and_eq_true]
  have h_dominates : dominates xs k = true := by
    simp_all only [Bool.and_eq_true]
  have sep := dominates_facts xs k h_dominates
  have split : sort xs = sort (xs.take k) ++ sort (xs.drop k) := by
    calc
      sort xs = sort (xs.take k ++ xs.drop k) := by rw [List.take_append_drop]
      _ = sort (xs.take k) ++ sort (xs.drop k) := sort_append_of_separated _ _ sep
  calc
    (sort xs).take k = (sort (xs.take k) ++ sort (xs.drop k)).take k := congrArg (List.take k) split
    _ = sort (xs.take k) := take_sorted_partition xs k

theorem cert_prefixOutranksTail_and_dominates (xs : List Post) (k : Nat)
    (h : (prefixOutranksTail xs k && dominates xs k) = true) : (sort xs).take k = sort (xs.take k) := by
  have h_prefixOutranksTail : prefixOutranksTail xs k = true := by
    simp_all only [Bool.and_eq_true]
  have h_dominates : dominates xs k = true := by
    simp_all only [Bool.and_eq_true]
  have sep := dominates_facts xs k h_dominates
  have split : sort xs = sort (xs.take k) ++ sort (xs.drop k) := by
    calc
      sort xs = sort (xs.take k ++ xs.drop k) := by rw [List.take_append_drop]
      _ = sort (xs.take k) ++ sort (xs.drop k) := sort_append_of_separated _ _ sep
  calc
    (sort xs).take k = (sort (xs.take k) ++ sort (xs.drop k)).take k := congrArg (List.take k) split
    _ = sort (xs.take k) := take_sorted_partition xs k

theorem cert_sorted_and_prefixSorted_and_prefixOutranksTail (xs : List Post) (k : Nat)
    (h : (guardA xs k && prefixSorted xs k && prefixOutranksTail xs k) = true) : (sort xs).take k = sort (xs.take k) := by
  have h_sorted : guardA xs k = true := by
    simp_all only [Bool.and_eq_true]
  have h_prefixSorted : prefixSorted xs k = true := by
    simp_all only [Bool.and_eq_true]
  have h_prefixOutranksTail : prefixOutranksTail xs k = true := by
    simp_all only [Bool.and_eq_true]
  have facts := guardA_facts xs k h_sorted
  have hs := facts.1
  have sep := facts.2
  have split : sort xs = sort (xs.take k) ++ sort (xs.drop k) := by
    calc
      sort xs = sort (xs.take k ++ xs.drop k) := by rw [List.take_append_drop]
      _ = sort (xs.take k) ++ sort (xs.drop k) := sort_append_of_separated _ _ sep
  calc
    (sort xs).take k = (sort (xs.take k) ++ sort (xs.drop k)).take k := congrArg (List.take k) split
    _ = sort (xs.take k) := take_sorted_partition xs k

theorem cert_sorted_and_prefixSorted_and_dominates (xs : List Post) (k : Nat)
    (h : (guardA xs k && prefixSorted xs k && dominates xs k) = true) : (sort xs).take k = sort (xs.take k) := by
  have h_sorted : guardA xs k = true := by
    simp_all only [Bool.and_eq_true]
  have h_prefixSorted : prefixSorted xs k = true := by
    simp_all only [Bool.and_eq_true]
  have h_dominates : dominates xs k = true := by
    simp_all only [Bool.and_eq_true]
  have facts := guardA_facts xs k h_sorted
  have hs := facts.1
  have sep := facts.2
  have split : sort xs = sort (xs.take k) ++ sort (xs.drop k) := by
    calc
      sort xs = sort (xs.take k ++ xs.drop k) := by rw [List.take_append_drop]
      _ = sort (xs.take k) ++ sort (xs.drop k) := sort_append_of_separated _ _ sep
  calc
    (sort xs).take k = (sort (xs.take k) ++ sort (xs.drop k)).take k := congrArg (List.take k) split
    _ = sort (xs.take k) := take_sorted_partition xs k

theorem cert_sorted_and_prefixOutranksTail_and_dominates (xs : List Post) (k : Nat)
    (h : (guardA xs k && prefixOutranksTail xs k && dominates xs k) = true) : (sort xs).take k = sort (xs.take k) := by
  have h_sorted : guardA xs k = true := by
    simp_all only [Bool.and_eq_true]
  have h_prefixOutranksTail : prefixOutranksTail xs k = true := by
    simp_all only [Bool.and_eq_true]
  have h_dominates : dominates xs k = true := by
    simp_all only [Bool.and_eq_true]
  have facts := guardA_facts xs k h_sorted
  have hs := facts.1
  have sep := facts.2
  have split : sort xs = sort (xs.take k) ++ sort (xs.drop k) := by
    calc
      sort xs = sort (xs.take k ++ xs.drop k) := by rw [List.take_append_drop]
      _ = sort (xs.take k) ++ sort (xs.drop k) := sort_append_of_separated _ _ sep
  calc
    (sort xs).take k = (sort (xs.take k) ++ sort (xs.drop k)).take k := congrArg (List.take k) split
    _ = sort (xs.take k) := take_sorted_partition xs k

theorem cert_prefixSorted_and_prefixOutranksTail_and_dominates (xs : List Post) (k : Nat)
    (h : (prefixSorted xs k && prefixOutranksTail xs k && dominates xs k) = true) : (sort xs).take k = sort (xs.take k) := by
  have h_prefixSorted : prefixSorted xs k = true := by
    simp_all only [Bool.and_eq_true]
  have h_prefixOutranksTail : prefixOutranksTail xs k = true := by
    simp_all only [Bool.and_eq_true]
  have h_dominates : dominates xs k = true := by
    simp_all only [Bool.and_eq_true]
  have facts := guardB_facts xs k (by simpa only [guardB, Bool.and_eq_true] using And.intro h_prefixSorted h_prefixOutranksTail)
  have hs := facts.1
  have sep := facts.2
  have split : sort xs = sort (xs.take k) ++ sort (xs.drop k) := by
    calc
      sort xs = sort (xs.take k ++ xs.drop k) := by rw [List.take_append_drop]
      _ = sort (xs.take k) ++ sort (xs.drop k) := sort_append_of_separated _ _ sep
  calc
    (sort xs).take k = (sort (xs.take k) ++ sort (xs.drop k)).take k := congrArg (List.take k) split
    _ = sort (xs.take k) := take_sorted_partition xs k

theorem cert_sorted_and_prefixSorted_and_prefixOutranksTail_and_dominates (xs : List Post) (k : Nat)
    (h : (guardA xs k && prefixSorted xs k && prefixOutranksTail xs k && dominates xs k) = true) : (sort xs).take k = sort (xs.take k) := by
  have h_sorted : guardA xs k = true := by
    simp_all only [Bool.and_eq_true]
  have h_prefixSorted : prefixSorted xs k = true := by
    simp_all only [Bool.and_eq_true]
  have h_prefixOutranksTail : prefixOutranksTail xs k = true := by
    simp_all only [Bool.and_eq_true]
  have h_dominates : dominates xs k = true := by
    simp_all only [Bool.and_eq_true]
  have facts := guardA_facts xs k h_sorted
  have hs := facts.1
  have sep := facts.2
  have split : sort xs = sort (xs.take k) ++ sort (xs.drop k) := by
    calc
      sort xs = sort (xs.take k ++ xs.drop k) := by rw [List.take_append_drop]
      _ = sort (xs.take k) ++ sort (xs.drop k) := sort_append_of_separated _ _ sep
  calc
    (sort xs).take k = (sort (xs.take k) ++ sort (xs.drop k)).take k := congrArg (List.take k) split
    _ = sort (xs.take k) := take_sorted_partition xs k

theorem example_B_beyond_A :
  guardB [⟨10,0⟩,⟨8,1⟩,⟨1,2⟩,⟨5,3⟩] 2 = true ∧
  guardA [⟨10,0⟩,⟨8,1⟩,⟨1,2⟩,⟨5,3⟩] 2 = false := by decide

theorem example_prefix_only_fails :
  prefixSorted [⟨10,0⟩,⟨8,1⟩,⟨11,2⟩,⟨5,3⟩] 2 = true ∧
  (sort [⟨10,0⟩,⟨8,1⟩,⟨11,2⟩,⟨5,3⟩]).take 2 ≠
    ([⟨10,0⟩,⟨8,1⟩,⟨11,2⟩,⟨5,3⟩] : List Post).take 2 := by
  simp [prefixSorted, sortedCheck, sort, List.mergeSort, List.merge, before, Before]
end TruthQuotient

#print axioms TruthQuotient.cert_unconditional
#print axioms TruthQuotient.cert_sorted
#print axioms TruthQuotient.cert_prefixSorted
#print axioms TruthQuotient.cert_prefixOutranksTail
#print axioms TruthQuotient.cert_dominates
#print axioms TruthQuotient.cert_sorted_and_prefixSorted
#print axioms TruthQuotient.cert_sorted_and_prefixOutranksTail
#print axioms TruthQuotient.cert_sorted_and_dominates
#print axioms TruthQuotient.cert_prefixSorted_and_prefixOutranksTail
#print axioms TruthQuotient.cert_prefixSorted_and_dominates
#print axioms TruthQuotient.cert_prefixOutranksTail_and_dominates
#print axioms TruthQuotient.cert_sorted_and_prefixSorted_and_prefixOutranksTail
#print axioms TruthQuotient.cert_sorted_and_prefixSorted_and_dominates
#print axioms TruthQuotient.cert_sorted_and_prefixOutranksTail_and_dominates
#print axioms TruthQuotient.cert_prefixSorted_and_prefixOutranksTail_and_dominates
#print axioms TruthQuotient.cert_sorted_and_prefixSorted_and_prefixOutranksTail_and_dominates
#print axioms TruthQuotient.A_implies_B
#print axioms TruthQuotient.topK_zero
#print axioms TruthQuotient.example_B_beyond_A
#print axioms TruthQuotient.example_prefix_only_fails

namespace TruthQuotient
inductive SourceExpr where
  | input : SourceExpr
  | sort : SourceExpr → SourceExpr
  | take : SourceExpr → SourceExpr
  deriving Repr, DecidableEq

def evalSource : SourceExpr → List Post → Nat → List Post
  | .input, xs, _ => xs
  | .sort e, xs, k => sort (evalSource e xs k)
  | .take e, xs, k => (evalSource e xs k).take k
end TruthQuotient

namespace TruthQuotient
def baselineExpr : SourceExpr := .take (.sort (.input))
def candidateExpr : SourceExpr := .sort (.take (.input))
def extractedReference (xs : List Post) (k : Nat) := evalSource baselineExpr xs k
def extractedCandidate (xs : List Post) (k : Nat) := evalSource candidateExpr xs k
def observedCandidateRoot : String := "929c7bf86d0a520aeba831cbad1faa34a1e11e24236cdfde7b6e83a01b905e90"
end TruthQuotient

namespace TruthQuotient
theorem source_unconditional : (true) = true ∧
    extractedReference [⟨(-1), 1⟩, ⟨(-1), 0⟩] 1 ≠ extractedCandidate [⟨(-1), 1⟩, ⟨(-1), 0⟩] 1 := by
  simpa only [extractedReference, extractedCandidate, baselineExpr, candidateExpr, evalSource] using cert_unconditional

theorem source_sorted (xs : List Post) (k : Nat)
    (h : (guardA xs k) = true) :
    extractedReference xs k = extractedCandidate xs k := by
  simpa only [extractedReference, extractedCandidate, baselineExpr, candidateExpr, evalSource] using (cert_sorted xs k h)

theorem source_prefixSorted : (prefixSorted ([⟨(-1), 1⟩, ⟨(-1), 0⟩]) 1) = true ∧
    extractedReference [⟨(-1), 1⟩, ⟨(-1), 0⟩] 1 ≠ extractedCandidate [⟨(-1), 1⟩, ⟨(-1), 0⟩] 1 := by
  simpa only [extractedReference, extractedCandidate, baselineExpr, candidateExpr, evalSource] using cert_prefixSorted

theorem source_prefixOutranksTail : (prefixOutranksTail ([⟨(-1), 2⟩, ⟨(-1), 0⟩, ⟨(-1), 1⟩]) 2) = true ∧
    extractedReference [⟨(-1), 2⟩, ⟨(-1), 0⟩, ⟨(-1), 1⟩] 2 ≠ extractedCandidate [⟨(-1), 2⟩, ⟨(-1), 0⟩, ⟨(-1), 1⟩] 2 := by
  simpa only [extractedReference, extractedCandidate, baselineExpr, candidateExpr, evalSource] using cert_prefixOutranksTail

theorem source_dominates (xs : List Post) (k : Nat)
    (h : (dominates xs k) = true) :
    extractedReference xs k = extractedCandidate xs k := by
  simpa only [extractedReference, extractedCandidate, baselineExpr, candidateExpr, evalSource] using (cert_dominates xs k h)

theorem source_sorted_and_prefixSorted (xs : List Post) (k : Nat)
    (h : (guardA xs k && prefixSorted xs k) = true) :
    extractedReference xs k = extractedCandidate xs k := by
  simpa only [extractedReference, extractedCandidate, baselineExpr, candidateExpr, evalSource] using (cert_sorted_and_prefixSorted xs k h)

theorem source_sorted_and_prefixOutranksTail (xs : List Post) (k : Nat)
    (h : (guardA xs k && prefixOutranksTail xs k) = true) :
    extractedReference xs k = extractedCandidate xs k := by
  simpa only [extractedReference, extractedCandidate, baselineExpr, candidateExpr, evalSource] using (cert_sorted_and_prefixOutranksTail xs k h)

theorem source_sorted_and_dominates (xs : List Post) (k : Nat)
    (h : (guardA xs k && dominates xs k) = true) :
    extractedReference xs k = extractedCandidate xs k := by
  simpa only [extractedReference, extractedCandidate, baselineExpr, candidateExpr, evalSource] using (cert_sorted_and_dominates xs k h)

theorem source_prefixSorted_and_prefixOutranksTail (xs : List Post) (k : Nat)
    (h : (prefixSorted xs k && prefixOutranksTail xs k) = true) :
    extractedReference xs k = extractedCandidate xs k := by
  simpa only [extractedReference, extractedCandidate, baselineExpr, candidateExpr, evalSource] using (cert_prefixSorted_and_prefixOutranksTail xs k h)

theorem source_prefixSorted_and_dominates (xs : List Post) (k : Nat)
    (h : (prefixSorted xs k && dominates xs k) = true) :
    extractedReference xs k = extractedCandidate xs k := by
  simpa only [extractedReference, extractedCandidate, baselineExpr, candidateExpr, evalSource] using (cert_prefixSorted_and_dominates xs k h)

theorem source_prefixOutranksTail_and_dominates (xs : List Post) (k : Nat)
    (h : (prefixOutranksTail xs k && dominates xs k) = true) :
    extractedReference xs k = extractedCandidate xs k := by
  simpa only [extractedReference, extractedCandidate, baselineExpr, candidateExpr, evalSource] using (cert_prefixOutranksTail_and_dominates xs k h)

theorem source_sorted_and_prefixSorted_and_prefixOutranksTail (xs : List Post) (k : Nat)
    (h : (guardA xs k && prefixSorted xs k && prefixOutranksTail xs k) = true) :
    extractedReference xs k = extractedCandidate xs k := by
  simpa only [extractedReference, extractedCandidate, baselineExpr, candidateExpr, evalSource] using (cert_sorted_and_prefixSorted_and_prefixOutranksTail xs k h)

theorem source_sorted_and_prefixSorted_and_dominates (xs : List Post) (k : Nat)
    (h : (guardA xs k && prefixSorted xs k && dominates xs k) = true) :
    extractedReference xs k = extractedCandidate xs k := by
  simpa only [extractedReference, extractedCandidate, baselineExpr, candidateExpr, evalSource] using (cert_sorted_and_prefixSorted_and_dominates xs k h)

theorem source_sorted_and_prefixOutranksTail_and_dominates (xs : List Post) (k : Nat)
    (h : (guardA xs k && prefixOutranksTail xs k && dominates xs k) = true) :
    extractedReference xs k = extractedCandidate xs k := by
  simpa only [extractedReference, extractedCandidate, baselineExpr, candidateExpr, evalSource] using (cert_sorted_and_prefixOutranksTail_and_dominates xs k h)

theorem source_prefixSorted_and_prefixOutranksTail_and_dominates (xs : List Post) (k : Nat)
    (h : (prefixSorted xs k && prefixOutranksTail xs k && dominates xs k) = true) :
    extractedReference xs k = extractedCandidate xs k := by
  simpa only [extractedReference, extractedCandidate, baselineExpr, candidateExpr, evalSource] using (cert_prefixSorted_and_prefixOutranksTail_and_dominates xs k h)

theorem source_sorted_and_prefixSorted_and_prefixOutranksTail_and_dominates (xs : List Post) (k : Nat)
    (h : (guardA xs k && prefixSorted xs k && prefixOutranksTail xs k && dominates xs k) = true) :
    extractedReference xs k = extractedCandidate xs k := by
  simpa only [extractedReference, extractedCandidate, baselineExpr, candidateExpr, evalSource] using (cert_sorted_and_prefixSorted_and_prefixOutranksTail_and_dominates xs k h)

theorem source_guarded (xs : List Post) (k : Nat) :
    (if (dominates xs k) then extractedCandidate xs k else extractedReference xs k) =
      extractedReference xs k := by
  split
  · rename_i h
    exact (source_dominates xs k h).symm
  · rfl
end TruthQuotient
#print axioms TruthQuotient.source_unconditional
#print axioms TruthQuotient.source_sorted
#print axioms TruthQuotient.source_prefixSorted
#print axioms TruthQuotient.source_prefixOutranksTail
#print axioms TruthQuotient.source_dominates
#print axioms TruthQuotient.source_sorted_and_prefixSorted
#print axioms TruthQuotient.source_sorted_and_prefixOutranksTail
#print axioms TruthQuotient.source_sorted_and_dominates
#print axioms TruthQuotient.source_prefixSorted_and_prefixOutranksTail
#print axioms TruthQuotient.source_prefixSorted_and_dominates
#print axioms TruthQuotient.source_prefixOutranksTail_and_dominates
#print axioms TruthQuotient.source_sorted_and_prefixSorted_and_prefixOutranksTail
#print axioms TruthQuotient.source_sorted_and_prefixSorted_and_dominates
#print axioms TruthQuotient.source_sorted_and_prefixOutranksTail_and_dominates
#print axioms TruthQuotient.source_prefixSorted_and_prefixOutranksTail_and_dominates
#print axioms TruthQuotient.source_sorted_and_prefixSorted_and_prefixOutranksTail_and_dominates
#print axioms TruthQuotient.source_guarded

open Lean TruthQuotient
deriving instance FromJson for TruthQuotient.Post
structure SourceWorkCase where
  posts : List Post
  k : Nat
  deriving FromJson

def main (args : List String) : IO Unit := do
  let text ← IO.FS.readFile args[0]!
  let cases : Array SourceWorkCase ← match Json.parse text >>= fun j => j.getObjValAs? (Array SourceWorkCase) "cases" with
    | .ok rows => pure rows
    | .error message => throw (IO.userError message)
  let rows := cases.map fun c => Json.mkObj [
    ("reference_ids", toJson ((extractedReference c.posts c.k).map Post.id)),
    ("candidate_ids", toJson ((extractedCandidate c.posts c.k).map Post.id)),
    ("guard", toJson (dominates c.posts c.k))]
  IO.println (Json.arr rows).compress
