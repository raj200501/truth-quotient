"""Bounded condition search followed by exact Lean theorem checking.

Supported expressions deliberately form a small DSL, not arbitrary Python code.
The same proof planner handles top-k and sort-prefix using reusable partition,
length, sorted-identity, and guard-soundness lemmas. No success is inferred from
bounded testing or from a failed proof attempt.
"""
from __future__ import annotations

import argparse
from collections import defaultdict
import hashlib
import itertools
import json
import os
from pathlib import Path
import random
import re
import shutil
import statistics
import subprocess
import sys
import time

PINNED_LEAN = "4.19.0"
APPROVED_AXIOMS = {"propext", "Quot.sound", "Classical.choice"}
LEAN_DIR = Path(__file__).with_name("lean")
PRIMITIVES = ("sorted", "prefixSorted", "prefixOutranksTail", "dominates")
LEAN_GUARDS = {"sorted": "guardA", "prefixSorted": "prefixSorted",
               "prefixOutranksTail": "prefixOutranksTail", "dominates": "dominates"}
Post = tuple[int, int]
# The condition each shortcut is claimed to be exact for, and the library lemma
# proving necessity (shortcut correct => condition). Sufficiency is the cert_*
# theorem generated for the same condition.
EXACT_CONDITIONS = {"top-k": (("prefixSorted", "prefixOutranksTail"), "guardB_necessary", ["guardB"]),
                    "sort-prefix": (("dominates",), "dominates_necessary", [])}


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def resolve_lean(executable: str | None) -> str | None:
    if not executable:
        return None
    invocation = str(Path(shutil.which(executable) or executable).absolute())
    try:
        # Preserve argv[0] for elan's `lean` proxy before locating the actual
        # toolchain binary. Resolving the proxy symlink first would run elan.
        queried = subprocess.run([invocation,"--print-prefix"],capture_output=True,text=True,timeout=10)
        if queried.returncode == 0 and queried.stdout.strip():
            binary = Path(queried.stdout.strip()) / "bin" / "lean"
            if binary.is_file():
                return str(binary.resolve())
    except (OSError,subprocess.TimeoutExpired):
        pass
    return invocation


def key(post: Post):
    return -post[0], post[1]


def reference(posts: list[Post], k: int) -> list[Post]:
    return sorted(posts, key=key)[:k]


def candidate(posts: list[Post], k: int, shortcut: str) -> list[Post]:
    return posts[:k] if shortcut == "top-k" else sorted(posts[:k], key=key)


def conditions(posts: list[Post], k: int) -> dict[str, bool]:
    prefix, tail = posts[:k], posts[k:]
    ordered = lambda xs: all(key(a) <= key(b) for a, b in zip(xs, xs[1:]))
    boundary = not prefix or all(key(prefix[-1]) <= key(b) for b in tail)
    worst = max(prefix, key=key) if prefix else None
    return {"sorted": ordered(posts), "prefixSorted": ordered(prefix),
            "prefixOutranksTail": boundary,
            "dominates": worst is None or all(key(worst) <= key(b) for b in tail)}


def enumerate_conditions():
    return [()] + [combo for size in range(1, len(PRIMITIVES) + 1)
                   for combo in itertools.combinations(PRIMITIVES, size)]


def condition_name(combo):
    return "_and_".join(combo) if combo else "unconditional"


def small_inputs(max_n=4):
    """All small score assignments AND ID orders, including tied scores."""
    for n in range(max_n + 1):
        for scores in itertools.product((-1, 0, 1), repeat=n):
            for ids in itertools.permutations(range(n)):
                posts = list(zip(scores, ids))
                for k in range(n + 3):
                    yield posts, k


def search(shortcut: str, max_n: int = 4):
    combos = enumerate_conditions()
    findings = {combo: {"condition": list(combo), "status": "survived_bounded_search", "satisfying_small_inputs": 0}
                for combo in combos}
    checked = 0
    for posts, k in small_inputs(max_n):
        checked += 1
        facts = conditions(posts, k)
        correct = reference(posts, k) == candidate(posts, k, shortcut)
        for combo in combos:
            row = findings[combo]
            holds = all(facts[p] for p in combo)
            if correct and not holds and "not_necessary_example" not in row:
                row["not_necessary_example"] = {"posts": posts, "k": k}
            if row["status"] == "disproved" or not holds:
                continue
            row["satisfying_small_inputs"] += 1
            if not correct:
                row.update(status="disproved", counterexample={"posts": posts, "k": k,
                           "reference": reference(posts, k), "candidate": candidate(posts, k, shortcut)})
    return findings, {"cases_checked": checked, "maximum_length": max_n,
                      "scores": [-1, 0, 1], "id_orders": "all permutations; unique nonnegative IDs",
                      "k": "0 through length+2", "role": "falsification only; never a proof"}


def guard_expr(combo, xs="xs", k="k"):
    return " && ".join(f"{LEAN_GUARDS[p]} {xs} {k}" for p in combo) if combo else "true"


def facts_plan(combo):
    """Return facts derivable from the conjunction using the fixed lemma library."""
    if "sorted" in combo:
        return "A"
    if "prefixSorted" in combo and "prefixOutranksTail" in combo:
        return "B"
    if "dominates" in combo:
        return "D"
    return None


def plan_proof(combo, shortcut):
    """A shared rewrite planner; there is no second-shortcut proof template."""
    facts = facts_plan(combo)
    has_sorted_prefix = "sorted" in combo or "prefixSorted" in combo
    if facts is None or (shortcut == "top-k" and not has_sorted_prefix):
        return None
    steps = ["separate-sort-over-append", "take-complete-first-partition"]
    if shortcut == "top-k":
        steps.append("erase-sort-of-sorted-prefix")
    return {"facts": facts, "steps": steps}


def render_theorem(combo, shortcut, name):
    plan = plan_proof(combo, shortcut)
    if plan is None:
        return None
    target = "xs.take k" if shortcut == "top-k" else "sort (xs.take k)"
    lines = [f"theorem {name} (xs : List Post) (k : Nat)",
             f"    (h : ({guard_expr(combo)}) = true) : (sort xs).take k = {target} := by"]
    for p in combo:
        lines += [f"  have h_{p} : {LEAN_GUARDS[p]} xs k = true := by",
                  "    simp_all only [Bool.and_eq_true]"]
    if plan["facts"] in {"A", "B"}:
        lemma = "guardA_facts" if plan["facts"] == "A" else "guardB_facts"
        premise = "h_sorted" if plan["facts"] == "A" else "(by simpa only [guardB, Bool.and_eq_true] using And.intro h_prefixSorted h_prefixOutranksTail)"
        lines += [f"  have facts := {lemma} xs k {premise}",
                  "  have hs := facts.1", "  have sep := facts.2"]
    else:
        lines += ["  have sep := dominates_facts xs k h_dominates"]
        if shortcut == "top-k":
            lines += ["  have hs := sortedCheck_sound (xs.take k) h_prefixSorted"]
    lines += ["  have split : sort xs = sort (xs.take k) ++ sort (xs.drop k) := by",
              "    calc", "      sort xs = sort (xs.take k ++ xs.drop k) := by rw [List.take_append_drop]",
              "      _ = sort (xs.take k) ++ sort (xs.drop k) := sort_append_of_separated _ _ sep",
              "  calc", "    (sort xs).take k = (sort (xs.take k) ++ sort (xs.drop k)).take k := congrArg (List.take k) split",
              "    _ = sort (xs.take k) := take_sorted_partition xs k"]
    if "erase-sort-of-sorted-prefix" in plan["steps"]:
        lines += ["    _ = xs.take k := sort_identity _ hs"]
    return "\n".join(lines)


def lean_posts(posts):
    return "[" + ", ".join(f"⟨({score}), {uid}⟩" for score, uid in posts) + "]"


def proof_source(findings, shortcut):
    source = LEAN_DIR.joinpath("TopK.lean").read_text()
    declarations, names = [], {}
    for combo, row in findings.items():
        name = "cert_" + condition_name(combo)
        if row["status"] == "disproved":
            ex = row["counterexample"]
            posts, k = lean_posts(ex["posts"]), ex["k"]
            fast = f"({posts} : List Post).take {k}"
            if shortcut == "sort-prefix":
                fast = f"sort ({fast})"
            declarations.append(f"theorem {name} : ({guard_expr(combo, '(' + posts + ')', str(k))}) = true ∧\n"
                                f"    (sort ({posts} : List Post)).take {k} ≠ {fast} := by\n"
                                "  simp [guardA, guardB, prefixSorted, prefixOutranksTail, dominates, boundaryCheck, sortedCheck, sort, List.mergeSort, List.merge, before, Before]")
            names[combo] = name
        else:
            proof = render_theorem(combo, shortcut, name)
            if proof is None:
                row.update(status="unknown", reason="No proof plan from the reusable lemma library; no counterexample found")
                continue
            declarations.append(proof)
            names[combo] = name
            row["proof_plan"] = plan_proof(combo, shortcut)
    declarations += ["theorem example_B_beyond_A :\n"
                     "  guardB [⟨10,0⟩,⟨8,1⟩,⟨1,2⟩,⟨5,3⟩] 2 = true ∧\n"
                     "  guardA [⟨10,0⟩,⟨8,1⟩,⟨1,2⟩,⟨5,3⟩] 2 = false := by decide",
                     "theorem example_prefix_only_fails :\n"
                     "  prefixSorted [⟨10,0⟩,⟨8,1⟩,⟨11,2⟩,⟨5,3⟩] 2 = true ∧\n"
                     "  (sort [⟨10,0⟩,⟨8,1⟩,⟨11,2⟩,⟨5,3⟩]).take 2 ≠\n"
                     "    ([⟨10,0⟩,⟨8,1⟩,⟨11,2⟩,⟨5,3⟩] : List Post).take 2 := by\n"
                     "  simp [prefixSorted, sortedCheck, sort, List.mergeSort, List.merge, before, Before]"]
    exact_combo, necessity, unfold = EXACT_CONDITIONS[shortcut]
    exact_row = findings.get(exact_combo)
    exact_names = []
    if exact_row is not None and exact_combo in names and exact_row["status"] != "disproved" \
            and "not_necessary_example" not in exact_row:
        target = "xs.take k" if shortcut == "top-k" else "sort (xs.take k)"
        necessary = (f"by simpa only [{', '.join(unfold)}] using {necessity} xs k h" if unfold
                     else f"{necessity} xs k h")
        declarations.append(f"/-- Exact boundary: the condition holds iff the shortcut equals the reference. -/\n"
                            f"theorem exact_condition (xs : List Post) (k : Nat) :\n"
                            f"    ({guard_expr(exact_combo)}) = true ↔ (sort xs).take k = {target} :=\n"
                            f"  ⟨{names[exact_combo]} xs k, fun h => {necessary}⟩")
        exact_row["exact_theorem"] = "TruthQuotient.exact_condition"
        exact_names = ["exact_condition"]
    all_names = list(names.values()) + exact_names + ["A_implies_B", "topK_zero", "example_B_beyond_A", "example_prefix_only_fails"]
    source += "\nnamespace TruthQuotient\n\n" + "\n\n".join(declarations) + "\nend TruthQuotient\n\n"
    source += "\n".join(f"#print axioms TruthQuotient.{name}" for name in all_names) + "\n"
    return source, names, all_names


def check_proof(path: Path, lean: str | None, names: list[str], timeout=120):
    result = {"status": "unknown", "file_sha256": sha256(path), "approved_axioms": sorted(APPROVED_AXIOMS),
              "theorems": {}, "toolchain": PINNED_LEAN}
    if re.search(r"\b(sorry|admit|axiom|native_decide|unsafe)\b", path.read_text()):
        return {**result, "reason": "Forbidden proof placeholder, axiom declaration, or trusted computation command"}
    if not lean:
        return {**result, "reason": "Lean not found; install the pinned toolchain or pass --lean"}
    try:
        version = subprocess.run([lean, "--version"], capture_output=True, text=True, timeout=10)
        result["version"] = version.stdout.strip()
        result["lean_binary_sha256"] = sha256(Path(lean))
        if version.returncode or not re.search(r"version " + re.escape(PINNED_LEAN) + r"[, )]", version.stdout):
            return {**result, "reason": "Requires pinned Lean " + PINNED_LEAN}
        checked = subprocess.run([lean, path.name], cwd=path.parent, capture_output=True, text=True, timeout=timeout)
    except (OSError, subprocess.TimeoutExpired) as exc:
        return {**result, "reason": str(exc)}
    transcript = checked.stdout + checked.stderr
    path.with_name("lean-check.log").write_text(transcript)
    result["exit_code"] = checked.returncode
    if sha256(path) != result["file_sha256"]:
        return {**result, "reason":"Proof artifact changed while Lean was checking it"}
    if checked.returncode or re.search(r"\b(sorryAx|declaration uses 'sorry')\b", transcript):
        return {**result, "reason": "Lean rejected the generated theorem file; see lean-check.log"}
    for name in names:
        qualified = "TruthQuotient." + name
        match = re.search(r"'" + re.escape(qualified) + r"' depends on axioms:\s*\[([^\]]*)\]", transcript)
        if match:
            axioms = [p.strip() for p in match.group(1).split(",") if p.strip()]
        elif f"'{qualified}' does not depend on any axioms" in transcript:
            axioms = []
        else:
            return {**result, "reason": "Missing axiom audit for " + qualified}
        if set(axioms) - APPROVED_AXIOMS:
            return {**result, "reason": "Unapproved axioms for " + qualified, "rejected_axioms": axioms}
        result["theorems"][qualified] = axioms
    return {**result, "status": "checked"}


def generated_workload(seed=20261208):
    rng = random.Random(seed)
    rows = []
    for n in (0, 8, 64, 512, 4096):
        for group in ("sorted", "sorted_prefix_shuffled_tail", "unsorted_prefix_best_set", "bad_tail", "random"):
            for _ in range(4):
                posts = [(rng.randint(-n, n), uid) for uid in range(n)]
                ordered = sorted(posts, key=key)
                k = min(n, max(1, min(32, n // 16)))
                if group == "sorted":
                    posts = ordered
                elif group == "sorted_prefix_shuffled_tail":
                    tail = ordered[k:]
                    rng.shuffle(tail)
                    posts = ordered[:k] + tail
                elif group == "unsorted_prefix_best_set":
                    posts = list(reversed(ordered[:k])) + ordered[k:]
                elif group == "bad_tail" and n > k and k:
                    posts = ordered[1:k + 1] + [ordered[0]] + ordered[k + 1:]
                else:
                    rng.shuffle(posts)
                rows.append({"posts": [{"score":s, "id":i} for s, i in posts], "k": k, "group": group})
    for scores, k in [([10,8,1,5],2),([10,8,11,5],2),([1,1,1],0),([1,0],8),([],4)]:
        rows.append({"posts":[{"score":s,"id":i} for i,s in enumerate(scores)], "k":k,"group":"edges"})
    return {"metadata": {"kind":"synthetic held-out workload; separate from bounded search inputs",
                         "seed": seed, "production_representativeness":"not established",
                         "frozen_before_measurement":True}, "cases":rows}


def validate_workload(value):
    if not isinstance(value, dict) or not isinstance(value.get("cases"), list) or not value["cases"]:
        raise ValueError("Workload must contain a nonempty cases array")
    for row in value["cases"]:
        if type(row.get("k")) is not int or row["k"] < 0 or not isinstance(row.get("posts"), list):
            raise ValueError("Each case needs nonnegative integer k and a posts array")
        ids = []
        for post in row["posts"]:
            if type(post.get("score")) is not int or type(post.get("id")) is not int or post["id"] < 0:
                raise ValueError("Posts need integer score and nonnegative integer id")
            ids.append(post["id"])
        if len(ids) != len(set(ids)):
            raise ValueError("Post IDs must be unique within each workload case")
        row.setdefault("group", "provided")
        if not isinstance(row["group"], str):
            raise ValueError("Case group must be a string")
    return value


def measure(output, lean, workload_path, shortcut, rounds, proof_digest):
    runtime = output / "Runtime.lean"
    proof_bytes = (output / "Proof.lean").read_bytes()
    if hashlib.sha256(proof_bytes).hexdigest() != proof_digest:
        return {"status":"unknown", "reason":"Proof artifact no longer matches the checked digest"}
    runtime.write_text("import Lean\n" + proof_bytes.decode() +
                       LEAN_DIR.joinpath("Benchmark.lean.inc").read_text())
    compiler = Path(lean).resolve().with_name("leanc")
    if not compiler.is_file():
        return {"status":"unknown", "reason":"Matching leanc compiler unavailable"}
    commands = [[lean, "-c", "Runtime.c", "Runtime.lean"],
                [str(compiler), "-O3", "-o", "runtime", "Runtime.c"],
                [str(output / "runtime"), str(workload_path), shortcut, str(rounds)]]
    environment = dict(os.environ)
    if sys.platform == "darwin":
        # Lean 4.19's bundled linker produces binaries rejected by newer dyld.
        # LEAN_CC is the toolchain's documented external-compiler mechanism.
        environment.setdefault("LEAN_CC", "/usr/bin/clang")
        environment.setdefault("MACOSX_DEPLOYMENT_TARGET", "13.0")
        commands[1].insert(1, "-L" + str(compiler.parent.parent / "lib"))
    runtime_digest = sha256(runtime)
    for index, command in enumerate(commands):
        try:
            completed = subprocess.run(command, cwd=output, capture_output=True, text=True,
                                       timeout=180, env=environment)
        except (OSError, subprocess.TimeoutExpired) as exc:
            return {"status":"unknown", "reason":str(exc)}
        (output / f"runtime-{index}.log").write_text(completed.stdout + completed.stderr)
        if completed.returncode:
            return {"status":"unknown", "reason":f"Native runtime step {index} failed; inspect runtime-{index}.log"}
        if sha256(runtime) != runtime_digest:
            return {"status":"unknown", "reason":"Runtime source changed during compilation or execution"}
    raw = json.loads(completed.stdout)
    (output / "measurements.json").write_text(json.dumps(raw, indent=2) + "\n")
    return {"status":"measured", "runtime_source_sha256":sha256(runtime), "raw":raw,
            "c_compiler":environment.get("LEAN_CC", "Lean bundled compiler"),
            "c_optimization":"-O3", "deployment_target":environment.get("MACOSX_DEPLOYMENT_TARGET")}


def summarize_measurements(raw):
    buckets = defaultdict(list)
    for row in raw["cases"]:
        buckets[str(row["n"])].append(row)
    summaries = {}
    for bucket, rows in buckets.items():
        fields = {}
        for policy in ("reference", "guarded_A", "guarded_B", "guarded_D"):
            sums = [sum(r["timings"][policy][i] / r["repetitions"] for r in rows) / len(rows)
                    for i in range(len(rows[0]["timings"][policy]))]
            fields[policy] = {"median_ns_per_case":statistics.median(sums), "round_means_ns":sums}
        for policy in ("guarded_A", "guarded_B", "guarded_D"):
            denominator = fields[policy]["median_ns_per_case"]
            fields[policy]["speedup_vs_reference"] = fields["reference"]["median_ns_per_case"] / denominator if denominator else None
        summaries[bucket] = {"cases":len(rows), **fields}
    return summaries


def write_readable_report(report, output):
    shortcut, audit, measurement = report["shortcut"], report["proof"], report["runtime"]
    coverage = report["workload"]["coverage"]
    readable = [f"Truth Quotient: {shortcut}", f"Proof checker: {audit['status']}",
                f"Order: {report['order']}", "", "Held-out workload coverage (synthetic unless supplied):"]
    policy_D = "prefixSorted_and_dominates" if shortcut == "top-k" else "dominates"
    for label,name in [("A","sorted"),("B","prefixSorted_and_prefixOutranksTail"),("D",policy_D)]:
        covered = coverage[name]
        row = report['conditions'][name]
        exactness = f"; exactness={row['exactness']}" if "exactness" in row else ""
        readable.append(f"{label} ({name}): {covered['satisfying_cases']}/{covered['total_cases']} satisfy the condition; "
                        f"condition status={row['status']}{exactness}")
    readable += ["",f"Native timing: {measurement['status']}",
                 "Speedup >1 means faster; includes the guard and fallback on unaccepted cases."]
    for n,values in measurement.get("by_input_length",{}).items():
        speeds = [f"{label} {values[policy]['speedup_vs_reference']:.3f}x"
                  for label,policy in [("A","guarded_A"),("B","guarded_B"),("D","guarded_D")]]
        readable.append(f"n={n}: " + "; ".join(speeds))
    readable += ["",report["scope"],"",
                 "See report.json for exact theorem dependencies, unknowns, counterexamples, hashes, and timing rounds."]
    (output / "report.txt").write_text("\n".join(readable)+"\n")


def certify(args):
    workload = validate_workload(json.loads(args.workload.read_text()) if args.workload else generated_workload(args.seed))
    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=True)
    phases = {}
    phase_start = time.perf_counter()
    findings, search_info = search(args.shortcut, args.search_max_n)
    phases["bounded_search"] = time.perf_counter() - phase_start
    source, names, all_names = proof_source(findings, args.shortcut)
    proof = output / "Proof.lean"
    proof.write_text(source)
    lean_invocation = args.lean or shutil.which("lean")
    if not lean_invocation:
        adjacent = Path(sys.executable).absolute().with_name("lean")
        if adjacent.is_file():
            lean_invocation = str(adjacent)
    lean = resolve_lean(lean_invocation)
    phase_start = time.perf_counter()
    audit = check_proof(proof, lean, all_names)
    phases["proof_check"] = time.perf_counter() - phase_start
    for combo, row in findings.items():
        if combo in names:
            row["theorem"] = "TruthQuotient." + names[combo]
        if row["status"] == "survived_bounded_search":
            row["status"] = "proven" if audit["status"] == "checked" else "unknown"
            if "exact_theorem" in row:
                row["exactness"] = "proven_exact" if row["status"] == "proven" else "unknown"
            elif "not_necessary_example" in row:
                row["exactness"] = "not_exact"
            else:
                row["exactness"] = "sufficient_only_not_shown_exact"
            if row["status"] == "unknown":
                row["reason"] = audit.get("reason", "Checker did not accept exact theorem")
        elif row["status"] == "disproved":
            row["counterexample_lean_checked"] = audit["status"] == "checked"
    workload_path = output / "workload.json"
    workload_path.write_text(json.dumps(workload, separators=(",", ":")) + "\n")
    coverage = {}
    workload_facts = [conditions([(p["score"],p["id"]) for p in row["posts"]],row["k"])
                      for row in workload["cases"]]
    for combo, finding in findings.items():
        passed = sum(all(facts[p] for p in combo) for facts in workload_facts)
        coverage[condition_name(combo)] = {"satisfying_cases":passed, "total_cases":len(workload["cases"]),
                    "condition_fraction":passed / len(workload["cases"]),
                    "proof_covered_fraction":passed / len(workload["cases"]) if finding["status"] == "proven" else None}
    phase_start = time.perf_counter()
    measurement = measure(output, lean, workload_path, args.shortcut, args.rounds, audit["file_sha256"]) if audit["status"] == "checked" else {
        "status":"unknown", "reason":"Native measurement requires a checked proof artifact and pinned toolchain"}
    phases["native_build_and_measurement"] = time.perf_counter() - phase_start
    if measurement["status"] == "measured":
        raw = measurement.pop("raw")
        for row, observed in zip(workload["cases"], raw["cases"], strict=True):
            posts, k = [(p["score"],p["id"]) for p in row["posts"]], row["k"]
            facts = conditions(posts,k)
            if (observed["A"] != facts["sorted"] or observed["B"] != (facts["prefixSorted"] and facts["prefixOutranksTail"])
                    or observed["prefixSorted"] != facts["prefixSorted"]
                    or observed["prefixOutranksTail"] != facts["prefixOutranksTail"]
                    or observed["D"] != facts["dominates"] or observed["reference_ids"] != [p[1] for p in reference(posts,k)]
                    or observed["candidate_ids"] != [p[1] for p in candidate(posts,k,args.shortcut)]
                    or not observed["guarded_outputs_match_reference"]):
                raise RuntimeError("Python search/workload semantics disagree with the compiled Lean definitions")
        measurement.update(by_input_length=summarize_measurements(raw),
                           semantics_crosscheck="All workload guards, reference outputs, and candidate outputs agree with compiled Lean",
                           includes="Guard evaluation, shortcut or reference fallback, and common output checksum; compilation and JSON parsing excluded",
                           implementation="Native compiled Lean definitions from the checked artifact; compiler/runtime are trusted execution components",
                           rounds=args.rounds)
        measurement["policy_conditions"] = {"guarded_A":["sorted"],
            "guarded_B":["prefixSorted","prefixOutranksTail"],
            "guarded_D": ["prefixSorted","dominates"] if args.shortcut == "top-k" else ["dominates"]}
    else:
        for value in coverage.values():
            value["proof_covered_fraction"] = None
        measurement["coverage_limitation"] = "Condition fractions use Python evaluation; compiled Lean guard agreement unavailable"
    from .review_context import build_context
    context = build_context(Path(__file__).resolve().parents[1],output)
    (output / "review-context.json").write_text(json.dumps(context,indent=2)+"\n")
    report = {"shortcut":args.shortcut, "reference":"sort(posts).take(k)",
              "candidate":"posts.take(k)" if args.shortcut == "top-k" else "sort(posts.take(k))",
              "order":"descending integer score, then ascending unique nonnegative post ID",
              "proof":audit, "search":search_info,
              "conditions":{condition_name(combo):row for combo,row in findings.items()},
              "workload":{"sha256":sha256(workload_path), "metadata":workload.get("metadata",{}), "coverage":coverage},
              "runtime":measurement, "scope":"Theorems concern the explicit Lean Post/List model and acceptance guards, not arbitrary imported application code",
              "review_context":{"status":context["status"],"file":"review-context.json",
                                "sha256":sha256(output / "review-context.json"),"practices_source":context["practices_source"]},
              "phase_seconds":phases,
              "generalization":"sort-prefix uses the same planner and lemma library; no dedicated second-shortcut theorem is supplied",
              "generated_at_unix":time.time()}
    (output / "report.json").write_text(json.dumps(report, indent=2) + "\n")
    write_readable_report(report,output)
    print(json.dumps({"shortcut":args.shortcut,"proof_status":audit["status"],
                      "proven_conditions":[condition_name(c) for c,r in findings.items() if r["status"]=="proven"],
                      "A":coverage["sorted"], "B":coverage["prefixSorted_and_prefixOutranksTail"],
                      "runtime_status":measurement["status"], "report":str(output / "report.json")},indent=2))
    return 0 if audit["status"] == "checked" and measurement["status"] == "measured" else 2


def main(argv=None):
    parser = argparse.ArgumentParser(prog="tq certify")
    parser.add_argument("shortcut", choices=["top-k","sort-prefix"])
    parser.add_argument("--output", type=Path)
    parser.add_argument("--workload", type=Path)
    parser.add_argument("--lean", help="Path to pinned Lean 4.19.0 executable")
    parser.add_argument("--seed", type=int, default=20261208)
    parser.add_argument("--search-max-n", type=int, choices=range(5), default=4)
    parser.add_argument("--rounds", type=int, choices=range(1,21), default=5)
    args = parser.parse_args(argv)
    if args.output is None:
        args.output = Path("data/cache/certify") / args.shortcut
    try:
        return certify(args)
    except (OSError,ValueError) as exc:
        print(f"tq certify: {exc}",file=sys.stderr)
        return 2
