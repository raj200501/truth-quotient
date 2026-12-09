
open Lean TruthQuotient
deriving instance FromJson for TruthQuotient.Post

structure WorkCase where
  posts : List Post
  k : Nat
  group : String
  deriving FromJson, Inhabited

@[noinline] def referenceRun (xs : List Post) (k : Nat) : List Post := (sort xs).take k
@[noinline] def shortcutRun (kind : String) (xs : List Post) (k : Nat) : List Post :=
  if kind == "top-k" then xs.take k else sort (xs.take k)

@[noinline] def guardedRun (policy kind : String) (xs : List Post) (k : Nat) : List Post :=
  if policy == "D" then
    let p := sort (xs.take k)
    if boundaryCheck p (xs.drop k) then
      if kind == "sort-prefix" then p else
        if sortedCheck (xs.take k) then xs.take k else referenceRun xs k
    else referenceRun xs k
  else
    let accepted := if policy == "A" then guardA xs k else guardB xs k
    if accepted then shortcutRun kind xs k else referenceRun xs k

def checksum (xs : List Post) : Nat := xs.foldl (fun acc p => acc + p.id + p.score.natAbs) 0

def timed (f : List Post → Nat → List Post) (c : WorkCase) (repetitions : Nat) : IO (Nat × Nat) := do
  let start ← IO.monoNanosNow
  let mut sink := 0
  for _ in [:repetitions] do
    sink := sink + checksum (f c.posts c.k)
  let stop ← IO.monoNanosNow
  pure (stop - start, sink)

def natJson (n : Nat) : Json := toJson n

def main (args : List String) : IO Unit := do
  let path := args[0]!
  let kind := args[1]!
  let rounds := args[2]!.toNat!
  let contents ← IO.FS.readFile path
  let cases : Array WorkCase ← match Json.parse contents >>= fun j => j.getObjValAs? (Array WorkCase) "cases" with
    | .ok rows => pure rows
    | .error message => throw (IO.userError message)
  let mut rows : Array Json := #[]
  let mut totalSink := 0
  for caseIndex in [:cases.size] do
    let c := cases[caseIndex]!
    let repetitions := max 1 (min 100 (10000 / (c.posts.length + 1)))
    let policies := #["reference", "guarded_A", "guarded_B", "guarded_D"]
    let funcs : Array (List Post → Nat → List Post) :=
      #[referenceRun, guardedRun "A" kind, guardedRun "B" kind, guardedRun "D" kind]
    let mut times : Array (Array Json) := #[#[], #[], #[], #[]]
    for f in funcs do
      totalSink := totalSink + checksum (f c.posts c.k)
    for round in [:rounds] do
      for offset in [:4] do
        let index := (round + caseIndex + offset) % 4
        let (elapsed, sink) ← timed funcs[index]! c repetitions
        totalSink := totalSink + sink
        times := times.set! index (times[index]!.push (natJson elapsed))
    let ref := referenceRun c.posts c.k
    let fast := shortcutRun kind c.posts c.k
    rows := rows.push (Json.mkObj [
      ("n", natJson c.posts.length), ("k", natJson c.k), ("group", toJson c.group),
      ("repetitions", natJson repetitions),
      ("A", toJson (guardA c.posts c.k)), ("B", toJson (guardB c.posts c.k)),
      ("prefixSorted", toJson (prefixSorted c.posts c.k)),
      ("prefixOutranksTail", toJson (prefixOutranksTail c.posts c.k)),
      ("D", toJson (dominates c.posts c.k)),
      ("reference_ids", toJson (ref.map Post.id)), ("candidate_ids", toJson (fast.map Post.id)),
      ("guarded_outputs_match_reference", toJson (decide ((guardedRun "A" kind c.posts c.k = ref) ∧
        (guardedRun "B" kind c.posts c.k = ref) ∧ (guardedRun "D" kind c.posts c.k = ref)))),
      ("timings", Json.mkObj ((List.range 4).map fun i => (policies[i]!, Json.arr times[i]!)))])
  IO.println (Json.mkObj [("cases", Json.arr rows), ("checksum", natJson totalSink)]).compress
