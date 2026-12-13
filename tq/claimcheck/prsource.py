"""Before and after code of a GitHub pull request, fetched lazily with git.

Only the commits and trees of the pull request's own history are fetched (one
round trip); file contents are fetched when first read.  The base is the commit
the pull request's first commit was made on: `head~N` along first parents, where
N is the number of the pull request's commits.
"""
import os
import re
import shutil
import subprocess

from .slicer import GitTree

URL = re.compile(r"github\.com[/:]([^/]+)/([^/]+?)(?:\.git)?/pull/(\d+)")


def parse_pr(url):
    match = URL.search(url)
    if not match:
        raise ValueError(f"not a GitHub pull request URL: {url}")
    return match.group(1), match.group(2), int(match.group(3))


class PullRequest:
    def __init__(self, owner, repo, number, workdir, commits=None, timeout=120):
        self.owner, self.repo, self.number = owner, repo, number
        self.commits = commits
        self.timeout = timeout
        self.dir = os.path.join(workdir, f"{owner}__{repo}")
        self.base = self.head = None
        self.error = None

    def git(self, *args, check=False):
        result = subprocess.run(["git", "-C", self.dir, *args], capture_output=True, timeout=self.timeout,
                                env=dict(os.environ, GIT_TERMINAL_PROMPT="0", GIT_ASKPASS="true"))
        if check and result.returncode != 0:
            raise RuntimeError(result.stderr.decode("utf-8", "replace").strip()[:300])
        return result

    def fetch(self):
        try:
            if not os.path.isdir(os.path.join(self.dir, ".git")):
                os.makedirs(self.dir, exist_ok=True)
                self.git("init", "-q", check=True)
                self.git("remote", "add", "origin", f"https://github.com/{self.owner}/{self.repo}", check=True)
                self.git("config", "extensions.partialClone", "origin")
            depth = (self.commits or 1) + 1
            ref = f"refs/claimcheck/pr/{self.number}"
            self.git("fetch", "-q", "--no-tags", "--filter=blob:none", f"--depth={depth}", "origin",
                     f"+pull/{self.number}/head:{ref}", check=True)
            self.head = self.git("rev-parse", ref, check=True).stdout.decode().strip()
            count = self.commits
            if count is None:
                count = 1
            base = self.git("rev-parse", f"{self.head}~{count}")
            if base.returncode != 0:
                self.git("fetch", "-q", "--no-tags", "--filter=blob:none", f"--deepen={count + 5}", "origin",
                         f"+pull/{self.number}/head:{ref}")
                base = self.git("rev-parse", f"{self.head}~{count}", check=True)
            self.base = base.stdout.decode().strip()
        except (RuntimeError, subprocess.TimeoutExpired, OSError) as error:
            self.error = str(error)[:300]
        return self

    def changed_files(self):
        out = self.git("diff", "--name-status", "--no-renames", self.base, self.head, check=True).stdout.decode("utf-8", "replace")
        files = []
        for line in out.splitlines():
            status, _, path = line.partition("\t")
            files.append((status, path))
        return files

    def trees(self):
        return GitTree(self.dir, self.base), GitTree(self.dir, self.head)

    def remove(self):
        shutil.rmtree(self.dir, ignore_errors=True)
