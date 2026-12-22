/-
Path-containment model for the security track.

Paths are segment lists. `normalize` is POSIX lexical normalization of an
absolute path (posixpath.normpath without the leading "/"). The correspondence
between Python's os.path/open and this model is a trusted assumption; symlinks,
hard links, mounts, and races are outside it.
-/
namespace TruthQuotient.PathSafety

def step (acc : List String) (s : String) : List String :=
  if s = "" ∨ s = "." then acc
  else if s = ".." then acc.dropLast
  else acc ++ [s]

def normalize (segs : List String) : List String := segs.foldl step []

/-- Untrusted user input, split on "/": `absolute` iff it starts with "/". -/
structure UserPath where
  absolute : Bool
  segs : List String
  deriving DecidableEq, Repr

/-- How the program joins: `os.path.join` (an absolute input replaces the base)
or string concatenation `base + "/" + user` (it never does). -/
inductive Join where
  | posix : Join
  | concat : Join
  deriving DecidableEq, Repr

/-- The joined path before normalization. -/
def joinRaw : Join → List String → UserPath → List String
  | .posix, base, u => if u.absolute then u.segs else base ++ u.segs
  | .concat, base, u => base ++ (if u.absolute then "" :: u.segs else u.segs)

/-- A path value the program holds: the raw join, or its normalization. -/
inductive PathVal where
  | raw : PathVal
  | norm : PathVal
  deriving DecidableEq, Repr

def evalVal (j : Join) : PathVal → List String → UserPath → List String
  | .raw, base, u => joinRaw j base u
  | .norm, base, u => normalize (joinRaw j base u)

/-- The path as the characters Python's string methods see. -/
def renderChars : List String → List Char
  | [] => ['/']
  | segs => segs.foldl (fun acc s => acc ++ '/' :: s.toList) []

/-- Guards, as Booleans the translator maps Python checks onto. -/
def notAbs (u : UserPath) : Bool := !u.absolute
def noDotDot (u : UserPath) : Bool := !(u.segs.contains "..")
/-- `value.startswith(base + os.sep)`: segment prefix and strictly longer. -/
def sepPrefix (base v : List String) : Bool := base.isPrefixOf v && decide (base.length < v.length)
/-- `value.startswith(base)` as a plain string test. -/
def strPrefix (base v : List String) : Bool := (renderChars base).isPrefixOf (renderChars v)

def Clean (s : String) : Prop := s ≠ "" ∧ s ≠ "." ∧ s ≠ ".."
def CleanPath (p : List String) : Prop := ∀ s ∈ p, Clean s

instance (s : String) : Decidable (Clean s) := inferInstanceAs (Decidable (_ ∧ _ ∧ _))
instance (p : List String) : Decidable (CleanPath p) := inferInstanceAs (Decidable (∀ s ∈ p, Clean s))

/-- The security property: the file the OS opens lies under `base`. -/
def Contained (base opened : List String) : Prop := base <+: opened

theorem foldl_noDotDot_prefix (segs acc : List String) (h : ∀ s ∈ segs, s ≠ "..") :
    acc <+: segs.foldl step acc := by
  induction segs generalizing acc with
  | nil => exact List.prefix_refl acc
  | cons s rest ih =>
    simp only [List.foldl_cons]
    have hs : s ≠ ".." := h s (by simp)
    have hrest : ∀ t ∈ rest, t ≠ ".." := fun t ht => h t (by simp [ht])
    have hstep : acc <+: step acc s := by
      unfold step
      by_cases h1 : s = "" ∨ s = "."
      · simp only [h1, ↓reduceIte]; exact List.prefix_refl acc
      · simp only [h1, hs, ↓reduceIte]; exact List.prefix_append acc [s]
    exact hstep.trans (ih (step acc s) hrest)

theorem foldl_clean (segs acc : List String) (h : CleanPath segs) :
    segs.foldl step acc = acc ++ segs := by
  induction segs generalizing acc with
  | nil => simp
  | cons s rest ih =>
    simp only [List.foldl_cons]
    have hs : Clean s := h s (by simp)
    have hrest : CleanPath rest := fun t ht => h t (by simp [ht])
    have hstep : step acc s = acc ++ [s] := by
      unfold step
      obtain ⟨h1, h2, h3⟩ := hs
      simp [h1, h2, h3]
    rw [hstep, ih _ hrest]
    simp

theorem step_clean (acc : List String) (s : String) (h : CleanPath acc) : CleanPath (step acc s) := by
  unfold step
  split
  · exact h
  · split
    · exact fun t ht => h t (List.dropLast_subset acc ht)
    · rename_i h1 h2
      intro t ht
      rcases List.mem_append.mp ht with ht | ht
      · exact h t ht
      · simp at ht
        subst ht
        refine ⟨?_, ?_, h2⟩ <;> intro e <;> apply h1 <;> simp [e]

theorem foldl_step_clean (segs acc : List String) (h : CleanPath acc) :
    CleanPath (segs.foldl step acc) := by
  induction segs generalizing acc with
  | nil => exact h
  | cons s rest ih => exact ih _ (step_clean acc s h)

theorem normalize_clean (segs : List String) : CleanPath (normalize segs) :=
  foldl_step_clean segs [] (fun _ h => by simp at h)

theorem normalize_idem (segs : List String) : normalize (normalize segs) = normalize segs := by
  show (normalize segs).foldl step [] = normalize segs
  rw [foldl_clean _ [] (normalize_clean segs)]
  simp

/-- Whatever path value reaches `open`, the OS resolves the same file. -/
theorem opened_eq (j : Join) (v : PathVal) (base : List String) (u : UserPath) :
    normalize (evalVal j v base u) = normalize (joinRaw j base u) := by
  cases v
  · rfl
  · exact normalize_idem _

theorem contained_of_noDotDot (base segs : List String) (hb : CleanPath base) (hd : ∀ s ∈ segs, s ≠ "..") :
    Contained base (normalize (base ++ segs)) := by
  unfold Contained normalize
  rw [List.foldl_append, foldl_clean base [] hb]
  simpa using foldl_noDotDot_prefix segs base hd

theorem noDotDot_mem (u : UserPath) (hd : noDotDot u = true) : ∀ s ∈ u.segs, s ≠ ".." := by
  intro s hs e
  subst e
  simp [noDotDot] at hd
  exact hd hs

/-- Proof rule 1: a relative input without ".." segments cannot leave a clean base. -/
theorem safe_of_notAbs_noDotDot (v : PathVal) (base : List String) (u : UserPath)
    (hb : CleanPath base) (ha : notAbs u = true) (hd : noDotDot u = true) :
    Contained base (normalize (evalVal .posix v base u)) := by
  rw [opened_eq]
  have habs : u.absolute = false := by simpa [notAbs] using ha
  simp only [joinRaw, habs, Bool.false_eq_true, ↓reduceIte]
  exact contained_of_noDotDot base u.segs hb (noDotDot_mem u hd)

/-- Proof rule 1c: with concatenation, no ".." segment suffices; a leading "/" only adds an empty segment. -/
theorem safe_of_noDotDot_concat (v : PathVal) (base : List String) (u : UserPath)
    (hb : CleanPath base) (hd : noDotDot u = true) :
    Contained base (normalize (evalVal .concat v base u)) := by
  rw [opened_eq]
  have hseg := noDotDot_mem u hd
  simp only [joinRaw]
  split
  · apply contained_of_noDotDot base _ hb
    intro s hs
    rcases List.mem_cons.mp hs with h | h
    · subst h; decide
    · exact hseg s h
  · exact contained_of_noDotDot base u.segs hb hseg

/-- Proof rule 2: a separator-aware prefix check on the normalized path. -/
theorem safe_of_sepPrefix_norm (j : Join) (v : PathVal) (base : List String) (u : UserPath)
    (hc : sepPrefix base (evalVal j .norm base u) = true) :
    Contained base (normalize (evalVal j v base u)) := by
  rw [opened_eq]
  have h : base.isPrefixOf (normalize (joinRaw j base u)) = true := by
    simp only [sepPrefix, evalVal, Bool.and_eq_true] at hc
    exact hc.1
  exact List.isPrefixOf_iff_prefix.mp h

end TruthQuotient.PathSafety

set_option linter.unusedVariables false
namespace TruthQuotient.PathSafety

theorem app_files__read_upload_open0_escapes :
    ["srv","data"].isPrefixOf (normalize (evalVal .posix .raw ["srv","data"] ⟨false, [".."]⟩)) = false := by decide

theorem app_files__read_upload_fixed_open0_contained (u : UserPath)
    (g0 : sepPrefix ["srv","data"] (evalVal .posix .norm ["srv","data"] u) = true) :
    Contained ["srv","data"] (normalize (evalVal .posix .norm ["srv","data"] u)) :=
  safe_of_sepPrefix_norm .posix .norm ["srv","data"] u g0

theorem app_files__read_report_open0_escapes :
    strPrefix ["srv","data"] (evalVal .posix .norm ["srv","data"] ⟨false, ["..","data2"]⟩) = true ∧
    ["srv","data"].isPrefixOf (normalize (evalVal .posix .norm ["srv","data"] ⟨false, ["..","data2"]⟩)) = false := by decide

theorem app_files__read_report_fixed_open0_contained (base : List String) (u : UserPath) (hb : CleanPath base)
    (g0 : strPrefix base (evalVal .posix .norm base u) = true) (g1 : sepPrefix base (evalVal .posix .norm base u) = true) :
    Contained base (normalize (evalVal .posix .norm base u)) :=
  safe_of_sepPrefix_norm .posix .norm base u g1

theorem app_files__read_avatar_open0_escapes :
    sepPrefix ["srv","data"] (evalVal .posix .raw ["srv","data"] ⟨false, [".."]⟩) = true ∧
    ["srv","data"].isPrefixOf (normalize (evalVal .posix .raw ["srv","data"] ⟨false, [".."]⟩)) = false := by decide

theorem app_files__read_avatar_fixed_open0_contained (u : UserPath)
    (g0 : sepPrefix ["srv","data"] (evalVal .posix .raw ["srv","data"] u) = true) (g1 : sepPrefix ["srv","data"] (evalVal .posix .norm ["srv","data"] u) = true) :
    Contained ["srv","data"] (normalize (evalVal .posix .norm ["srv","data"] u)) :=
  safe_of_sepPrefix_norm .posix .norm ["srv","data"] u g1

theorem app_files__read_note_open0_contained (base : List String) (u : UserPath) (hb : CleanPath base)
    (g0 : notAbs u = true) (g1 : noDotDot u = true) :
    Contained base (normalize (evalVal .posix .raw base u)) :=
  safe_of_notAbs_noDotDot .raw base u hb g0 g1

theorem app_files__read_export_open0_contained (u : UserPath)
    (g0 : sepPrefix ["srv","data"] (evalVal .concat .norm ["srv","data"] u) = true) :
    Contained ["srv","data"] (normalize (evalVal .concat .norm ["srv","data"] u)) :=
  safe_of_sepPrefix_norm .concat .norm ["srv","data"] u g0

theorem app_files__read_log_open0_escapes :
    ["srv","data"].isPrefixOf (normalize (evalVal .concat .raw ["srv","data"] ⟨false, [".."]⟩)) = false := by decide

theorem app_files__read_log_fixed_open0_contained (u : UserPath)
    (g0 : sepPrefix ["srv","data"] (evalVal .concat .norm ["srv","data"] u) = true) :
    Contained ["srv","data"] (normalize (evalVal .concat .norm ["srv","data"] u)) :=
  safe_of_sepPrefix_norm .concat .norm ["srv","data"] u g0

theorem app_files__read_concat_safe_open0_contained (u : UserPath)
    (g0 : noDotDot u = true) :
    Contained ["srv","data"] (normalize (evalVal .concat .raw ["srv","data"] u)) :=
  safe_of_noDotDot_concat .raw ["srv","data"] u (by decide) g0

theorem app_files__read_relative_only_open0_escapes :
    noDotDot ⟨true, ["."]⟩ = true ∧
    ["srv","data"].isPrefixOf (normalize (evalVal .posix .raw ["srv","data"] ⟨true, ["."]⟩)) = false := by decide

theorem app_files__read_relative_only_fixed_open0_contained (u : UserPath)
    (g0 : noDotDot u = true) (g1 : sepPrefix ["srv","data"] (evalVal .posix .norm ["srv","data"] u) = true) :
    Contained ["srv","data"] (normalize (evalVal .posix .norm ["srv","data"] u)) :=
  safe_of_sepPrefix_norm .posix .norm ["srv","data"] u g1

end TruthQuotient.PathSafety

#print axioms TruthQuotient.PathSafety.app_files__read_upload_open0_escapes
#print axioms TruthQuotient.PathSafety.app_files__read_upload_fixed_open0_contained
#print axioms TruthQuotient.PathSafety.app_files__read_report_open0_escapes
#print axioms TruthQuotient.PathSafety.app_files__read_report_fixed_open0_contained
#print axioms TruthQuotient.PathSafety.app_files__read_avatar_open0_escapes
#print axioms TruthQuotient.PathSafety.app_files__read_avatar_fixed_open0_contained
#print axioms TruthQuotient.PathSafety.app_files__read_note_open0_contained
#print axioms TruthQuotient.PathSafety.app_files__read_export_open0_contained
#print axioms TruthQuotient.PathSafety.app_files__read_log_open0_escapes
#print axioms TruthQuotient.PathSafety.app_files__read_log_fixed_open0_contained
#print axioms TruthQuotient.PathSafety.app_files__read_concat_safe_open0_contained
#print axioms TruthQuotient.PathSafety.app_files__read_relative_only_open0_escapes
#print axioms TruthQuotient.PathSafety.app_files__read_relative_only_fixed_open0_contained
