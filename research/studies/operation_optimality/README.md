# Minimum operations, with a stated boundary

The pipeline now asks: **Can this Python operation return the required result with the fewest modeled operations?** A matching Python/Lean execution is only a translation check. The optimality argument is a Lean-checked lower bound over every program in the supported grammar.

The [saved report](results/summary.json) comes from real baseline/dirty-worktree source files, selected through the Merkle change pipeline. It includes source and tool hashes, proof audits, coverage, and timing measurements. The emitted [Python shortcut](results/top_posts/optimization/Optimized.py), [guarded version](results/top_posts/optimization/Guarded.py), and [standalone Lean proof](results/top_posts/optimization/Optimality.lean) are available alongside the captured sources.

For `sorted(posts, key=rank_key)[:k]`, let `n = len(posts)` and `m = min(k,n)`. The model charges one output-list slot write or rank-key evaluation per unit. A sort additionally pays an arbitrary nonnegative internal charge `S`, so the reference costs `2n + m + S(posts)`. A slice costs `m`.

Under condition B (sorted prefix, no better-ranked item in the tail), the slice is correct. Every equivalent **fresh-list** expression in `input | sort(e) | take(e,k)` costs at least `m`; the slice reaches that lower bound. The proof quantifies over every finite expression and every nonnegative `S`, regardless of the proposal search's depth limit. For the `[10,8,1,5]`, `k=2` example, the body therefore takes 2 modeled operations against at least 10 for the reference.

| Result on the held-out synthetic workload | Cases |
|---|---:|
| Whole-list condition A | 43 / 105 |
| Prefix-and-tail condition B | 60 / 105 |
| Additional cases covered by B | 17 |
| Cases without a body-optimality certificate | 45 / 105 |

For covered inputs, the modeled cost and lower bound coincide: the optimality gap is zero. This is a statement about this workload and model, not an estimated probability of correctness on arbitrary code.

The reference and generated Python both return fresh outer lists. Returning the input alias is disallowed even when `k >= n`. A source function that secretly sorts into an unused variable and then returns a slice cannot borrow the slice's minimum certificate.

The generated guard validates inputs and checks B without constructing prefix/tail slices. Its cost is included in measurements. The policy theorem adds the **same arbitrary guard/validation cost G** to each competing body and uses the same fallback. Choosing the best guard, eliminating validation using a caller invariant, or finding the fastest Python implementation is still outside this minimum proof. The Python translation and abstract cost correspondence remain trusted.

In the saved `n=4096` batch, the generated guarded version for `top_posts` achieves only **0.45×** the reference's speed (roughly 2.2× as much time). The body reaches its operation lower bound, but full input validation and guarding outweigh the savings in this experiment. The per-case timing rounds are retained in [costs.json](results/top_posts/optimization/costs.json).

The second supplied change, `sorted(posts[:k], key=rank_key)`, retains its correctness certificate under the broader `dominates` condition. Its optimality is reported as **unknown**. The optimizer can generate a slice for the same reference under B, but does not transfer `dominates` coverage to that narrower guarantee.

Reproduce with the pinned Lean 4.19.0 toolchain:

```sh
python research/studies/operation_optimality/run_demo.py --output data/cache/operation-optimality/new-run
TQ_LEAN=/path/to/lean python -m pytest -q
```

The experiment also edits an imported ranking helper: the old certificate becomes stale, and reanalysis records unsupported semantics as unknown. `--save-results NEW_DIRECTORY` saves compact proof/source artifacts; the full generated workload and timings remain in the chosen output tree.
