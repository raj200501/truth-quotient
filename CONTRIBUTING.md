# Contributing

This repository is a research prototype. It has **no open-source license yet**, so pull requests from outside
cannot be merged until one is chosen. Issues are welcome now, above all reports of a verdict that looks wrong.

## Report a verdict that looks wrong

Open an issue with the **A Claim Check verdict looks wrong** form. Earlier wrong verdicts were turned into the
hunt's test pairs ([`research/studies/claim_check/hunt/`](research/studies/claim_check/hunt/README.md)) and then
into fixes, so a precise report is the most useful thing you can send. Give:

- the version of Claim Check you ran (the ref in your workflow's `uses:` line, or the commit of your checkout) and
  how it ran (the Action, or `tq claim-check` on the command line, with or without root);
- the verdict: a counterexample (tier A or B), "no difference" on N inputs, or "not checked" with its reason;
- for a counterexample, the call and both outcomes as the comment shows them, and what the repro script printed;
- why you think the verdict is wrong. The two questions the study's reviewers answer are a good guide
  ([`adjudication.md`](research/studies/claim_check/adjudication.md)): does the input fit what the function is for,
  and was the change stated in the pull request, or plainly required by what it set out to do?

Paste only code you may share in public. A repro script runs the pull request's code with no sandbox, so run one
from code you do not trust only in a throwaway container or virtual machine. To report a vulnerability, follow
[`SECURITY.md`](SECURITY.md) instead of opening an issue.

## Run the tests

The steps CI runs ([`.github/workflows/tests.yml`](.github/workflows/tests.yml)), on Linux with Python 3.12 or
3.13:

```sh
python -m pip install -e ".[mainprise,claimcheck,test]"
python -m pytest -q -rs -m "not root"
```

The proof tests need Lean (the version in [`lean-toolchain`](lean-toolchain)) and skip without it; point `TQ_LEAN`
at its `lean` binary to run them. The sandbox's isolation tests and the pilot runner's tests need root:

```sh
sudo "$(command -v python)" -B -m pytest -q -rs -p no:cacheprovider -m root tests/test_claimcheck.py tests/test_claimcheck_action.py
sudo "$(command -v python)" -B -m pytest -q -rs -p no:cacheprovider tests/test_pilot_runner.py
```

The Mainprise prototype also runs on Python 3.11, where Claim Check's tests skip.

## Change the checker

- **The checker checks itself.** A change to `tq/claimcheck/` keeps `tq self-check` passing (its known answers,
  its own source, sabotaged copies of itself, and nothing lost against the trusted version named in
  [`.github/trusted-verifier`](.github/trusted-verifier)), the same command CI runs:

  ```sh
  sudo "$(command -v python)" -B -m tq self-check --trusted "$(cat .github/trusted-verifier)"
  ```

- **Numbers come with the commit they ran on.** A change that can move a verdict runs the validations again
  ([`docs/CLAIM_CHECK.md`](docs/CLAIM_CHECK.md#validation)) and states what changed.
- **Words.** A difference the checker finds is a counterexample: the claim is contradicted on this input. It is
  not called a bug, since the change may be intended. "No difference" on N inputs is evidence, not a proof.
- **The study.** [`PLAN.md`](research/studies/claim_check/PLAN.md) changes only by a numbered revision committed
  before the run it governs. Records of runs on real pull requests, repro scripts, adjudication packets and the
  projects' code or names stay out of the repository: only counts are committed.
