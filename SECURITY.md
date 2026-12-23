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
  the run away from other processes; and resource limits. Without root only the resource limits hold: the
  checker's audit hook guards against accidents, not against code written to get past it. The gaps that are known
  are listed under [Limits](docs/CLAIM_CHECK.md#limits). A way out of the root sandbox beyond those, or a way for a
  pull request to change what the check reports about it, is in scope.
- **`tq optimize` and `tq security-check` run functions extracted from the repository they analyse,** in the same
  process, after checking that each function stays inside the subset they model. They are not sandboxes: run them
  only on code you would run yourself.
- **The Mainprise CLI** reads pull-request metadata with a read-only token. Its data flow is in
  [`docs/PILOT_SECURITY.md`](docs/PILOT_SECURITY.md).
