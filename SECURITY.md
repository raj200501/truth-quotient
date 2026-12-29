# Security policy

This repository is a research prototype. If you find a vulnerability in its code, please report it privately
through GitHub's private vulnerability reporting (the repository's **Security** tab, then **Report a
vulnerability**) rather than in a public issue.

What is in scope, in particular:

- **Claim Check runs the code of the pull request it checks.** It does so inside the sandbox described in
  [`docs/CLAIM_CHECK.md`](docs/CLAIM_CHECK.md#safety). When it runs as root or through sudo on Linux, the
  operating system holds the code with the layers the host allows (the JSON result says which): an unprivileged
  user; no network; process and IPC namespaces of its own; a memory cgroup; a read-only file system whose only
  writable folders are private temporary ones, gone when the run ends, with Landlock keeping writes to those and
  the run away from other processes; a seccomp filter; and resource limits. Without root only the resource limits
  hold: the checker's audit hook guards against accidents, not against code written to get past it. The gaps that
  are known are listed under [Limits](docs/CLAIM_CHECK.md#limits). A way out of the root sandbox beyond those is in
  scope.
- **What the check reports is evidence about ordinary code, not a defence against code that targets the check.**
  The code under test runs in the same process as the comparison of its results, so a pull request whose code is
  written to deceive the check can change what the check reports about it (for example, report no difference
  where there is one). The sandbox keeps such code from reaching the host; it does not keep it honest. A way for
  a pull request to change the check's report is therefore not a vulnerability in this sense, and the report
  should not be the only review of code from someone who may be hostile.
- **Repro scripts are not sandboxed.** A repro script (the CLI's `--repro-dir`, the Action's artifact) runs the
  pull request's code, both versions, in an ordinary Python process with the rights of whoever runs it. The
  code can tell that run from the checker's sandboxed ones. Run a script from a pull request you do not trust
  only in a throwaway container or virtual machine. Each script says so at its top.
- **`tq optimize` and `tq security-check` run functions extracted from the repository they analyse,** in the same
  process, after checking that each function stays inside the subset they model. They are not sandboxes: run them
  only on code you would run yourself.
- **The Mainprise CLI** reads pull-request metadata with a read-only token. Its data flow is in
  [`docs/PILOT_SECURITY.md`](docs/PILOT_SECURITY.md).
