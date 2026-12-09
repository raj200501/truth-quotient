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
