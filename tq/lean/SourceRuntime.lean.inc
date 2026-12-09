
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
    ("guard", toJson (__SOURCE_GUARD__))]
  IO.println (Json.arr rows).compress
