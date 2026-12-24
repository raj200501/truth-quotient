"""The Rattle-to-TLA+ compiler of research/studies/rattle_port/tla: the committed modules are what it writes, and it
refuses what it does not model.  TLC itself (Java) runs in that folder's check.py, not here."""
import importlib.util
import os

import pytest

PORT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "research", "studies", "rattle_port")
spec = importlib.util.spec_from_file_location("rattle2tla", os.path.join(PORT, "tla", "rattle2tla.py"))
rattle2tla = importlib.util.module_from_spec(spec)
spec.loader.exec_module(rattle2tla)


def read(*parts):
    with open(os.path.join(PORT, *parts), encoding="utf-8") as handle:
        return handle.read()


CODE, SPECS = read("rattle", "src", "lib.rt"), read("rattle", "specs", "Lib.antt")
INVARIANTS = read("rattle", "proofs", "Invariants.antt")


def compile_body(body, result="usize", clauses="", params="keys: &[u64], k: usize"):
    source = f'#![targets("x86_64-linux")]\n#[total]\npub fn f({params}) -> {result} {clauses}\n{{\n{body}\n}}\n'
    return rattle2tla.compile_source(source, SPECS)["f"][0]


def test_the_committed_modules_are_the_compilers_output():
    modules = rattle2tla.compile_source(CODE, SPECS)
    assert all(total for _, total in modules.values())
    wanted = {f"{name}.tla": text for name, (text, _) in modules.items()}
    wanted.update({f"{name}_inductive.tla": text for name, text in
                   rattle2tla.compile_inductive(CODE, SPECS, INVARIANTS).items()})
    assert sorted(os.listdir(os.path.join(PORT, "tla", "generated"))) == sorted(wanted)
    for name, text in wanted.items():
        assert text == read("tla", "generated", name), f"{name}: run rattle2tla.py again"


def test_the_right_side_of_a_short_circuit_is_an_obligation_only_when_it_runs():
    text = compile_body("if k < keys.len() && keys[k] > 0 { return 1; }\n0")
    assert "IF ~((((k < Len(keys))) => (k < Len(keys))))" in text
    text = compile_body("if k >= keys.len() || keys[k] > 0 { return 1; }\n0")
    assert "IF ~((~((k >= Len(keys))) => (k < Len(keys))))" in text


@pytest.mark.parametrize("body, why", [
    ("k * 2", "'*'"),
    ("let x = k as u32; 0", "expected ';'"),
    ("loop { }", "'loop'"),
    ("keys.first()", "first"),
    ("f(keys, k)", "recursion"),
    ("g(k)", "call of g"),
    ("k = true; 0", "bool assigned to a int"),
    ("while k < 1 { }", "does not return a value"),
    ("if k < 1 { return 1; }", "does not return a value"),
    ("true", "returns a bool"),
    ("missing", "not a local"),
])
def test_what_is_not_modelled_is_refused(body, why):
    with pytest.raises(rattle2tla.Unsupported, match=why.replace("(", r"\(").replace("*", r"\*")):
        compile_body(body)


@pytest.mark.parametrize("clauses, why", [
    ("ensures { result ≡ other }", "not in scope"),
    ("requires hit { k ≡ 0 }", "named or unusual clause"),
    ("ensures io { k ≡ 0 }", "named or unusual clause"),
    ("ensures* { k ≡ 0 }", "named or unusual clause"),
    ("ensures { (s : List ℕ) ≡ result }", "expected '→' or '×'"),
    ("ensures { (x : Bool) → result ≡ 0 }", "a bound Bool"),
    ("requires { specs.Missing keys.now }", "not in scope"),
])
def test_a_clause_outside_the_subset_is_refused(clauses, why):
    with pytest.raises(rattle2tla.Unsupported, match=why):
        compile_body("0", clauses=clauses)


def test_a_crate_that_does_not_fix_the_width_of_usize_is_refused():
    with pytest.raises(rattle2tla.Unsupported, match="targets"):
        rattle2tla.compile_source(CODE.replace('#![targets("x86_64-linux")]', ""), SPECS)


@pytest.mark.parametrize("old, new, why", [
    ("  loop-j-measure = λ now. now.n - now.j;\n", "", "no measure for loop-j"),
    ("  loop-x = λ now. now.copy ++ now.x-iterator ≡ now.keys.now;\n", "", "no invariant for loop-x"),
    ("  loop-x = ", "  loop-y = ", "no invariant for loop-x"),
    ("  loop-x = ", "  loop-y = λ now. 0 ≤ 0;\n  loop-x = ", "no loop for loop-y"),
    ("× (1 ≤ now.i)", "× (1 ≤ now.j)", "now.j' is not in scope"),
    ("abbrev pub top_k {𝓁} : top_k-given {𝓁, _}\ntop_k =", "abbrev pub other {𝓁} : top_k-given {𝓁, _}\nother =", "does not have"),
])
def test_invariants_that_do_not_fit_the_code_are_refused(old, new, why):
    assert INVARIANTS.count(old) == 1
    with pytest.raises(rattle2tla.Unsupported, match=why):
        rattle2tla.compile_inductive(CODE, SPECS, INVARIANTS.replace(old, new))
