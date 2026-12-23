# Security policy

This repository is a research prototype. If you find a vulnerability in its code, please report it privately
through GitHub's private vulnerability reporting (the repository's **Security** tab, then **Report a
vulnerability**) rather than in a public issue.

What is in scope, in particular:

- **Claim Check runs the code of the pull request it checks.** It does so inside the sandbox described in
  [`docs/CLAIM_CHECK.md`](docs/CLAIM_CHECK.md) (when it runs as root or through sudo, an unprivileged user, no
  network, and a read-only file system whose only writable folders are private temporary ones, gone when the run
  ends, with Landlock keeping it to those and away from every other process; always, CPU and memory limits, and no
  file writes outside those private folders). A way out of that sandbox,
  or a way for a pull request to change what the check reports about it, is in scope.
- **`tq optimize` and `tq security-check` run functions extracted from the repository they analyse,** in the same
  process, after checking that each function stays inside the subset they model. They are not sandboxes: run them
  only on code you would run yourself.
- **The Mainprise CLI** reads pull-request metadata with a read-only token. Its data flow is in
  [`docs/PILOT_SECURITY.md`](docs/PILOT_SECURITY.md).
