"""Blind adjudication of Claim Check counterexamples (PLAN.md: "Blind adjudication", "Adjudicated outcome", KC2).

packets: for every distinct counterexample of a pull request (both evidence tiers), a blind packet OUT_DIR/<id>.md for
the reviewers, and OUT_DIR/key.json, the private key they never see (packet id -> record id, repository, number,
function, path, tier, caveats, claim type, merged, and "functions": every function the packet stands for).  Changed
functions whose counterexamples have the same call (the comment that names the function a module load was checked for
left out) and the same old and new outcomes are one counterexample, one cause counted once (distinct_key): the
functions of a module that fails to load, say.  Its packet shows the first of them in the record's order and names the
others; its tier in the key is the strongest of theirs.  A packet id is the first 8 hex digits of sha256 over the seed,
the record id and the function the packet shows as the runner keys it (path::qualname, so that two functions of one
name in different files get different ids); the key lists the packets in id order.  A packet holds:
- the pull request's title and description (the description from the frame's body column), with the agent's name
  removed: every agent name the frame uses (a multi-word label such as "Acme_Code" in any spacing, and each of its
  words that is not a vendor's or a generic word: "Acme"; a name that is also an everyday programming word, ORDINARY,
  only capitalized or as a mention, a branch prefix or a host), every bot login the frame's pull requests were opened
  from, lines that sign the text as an agent's or a bot's ("Generated with ...", "PR created automatically by ...",
  "Requested by ...", and a footer below a last rule that names the agent), co-author trailers, links to an agent's
  pages or sessions, and HTML comments (GitHub shows none of them).  The code, the input and the outcomes are shown as
  they are (the key says where they name an agent or a bot anyway);
- the function's old and new code in full, a method under the header lines of its class, fetched at the record's base
  and head the way run_aidev.py fetches a pull request (git, file contents on demand) into --work, and only read; for
  an "affected" function (its code unchanged, a module-level name it reads changed) also the module-level statements
  of its file in both versions; when the difference is that a module fails to load, the module-level statements of
  both versions of that module (and of the function's own file when that is another one) instead of the function,
  with the bodies of the functions the failing line uses, or the whole module when it has fewer than
  WHOLE_MODULE_LINES lines;
- the input exactly as the record's call shows it;
- both outcomes in plain words, complete as far as the record keeps them: the value returned, or the exception raised
  with its type and message, the state of the arguments or module after the call where the record has it, what was
  printed on standard output and on standard error, and the exit status where a version exits.  Where the record
  itself cut a text (the engine keeps 400 characters of a value, 200 of a message or of printed output, 160 of a
  state), the packet says so.
Nothing about evidence tiers, caveats, the strength of the difference, search phases or the engine's notes.  Text this
script cuts for length is marked.  For each packet the key also lists what the packet could not include ("missing": code
that could not be fetched, text the record cut) and the parts shown as they are that name an agent or a bot
("agent_named_in").

tally: reads the key and the reviewers' answers (one JSON object per line: packet, reviewer, fits yes|borderline|no,
stated yes|no, fits_reason, stated_reason).  A reviewer confirms a packet when fits is "yes" and stated is "no"
(borderline does not count as fitting).  Each packet needs two answers from different reviewers; where their
confirmations differ, a third reviewer's answer (--third) decides.  Packets without that are not decided and count as
not confirmed.  It prints the confirmed share per evidence tier (KC2 compares the tier-A share with 70%), the same by
claim type and by merged, the packets still needing a third answer, the agreement of the first two answers (raw and
Cohen's kappa, for fits and for stated), why the packets decided as not confirmed are not (by the answers that decided
each: the change is stated or plainly required, the input does not fit, both, or mixed), and the person-check subset:
the ceil(20%) packets whose sha256(seed + id) sorts first, with a fixed seed, written to person_check.txt next to the
answers.  With --counts it prints instead what
can be committed: the same counts as JSON with a 95% Clopper-Pearson interval for each share, and no packet ids (with
the public draw and the fixed seed, an id could be traced to its pull request and function); --about TEXT records how
the answers were made.

The packets and the key embed the projects' code and pull-request text: they stay outside the repository.

Usage: python adjudicate.py packets RECORDS.jsonl OUT_DIR [--frame PARQUET] [--work DIR] [--seed N]
       python adjudicate.py tally KEY.json ANSWERS.jsonl [--third THIRD.jsonl] [--json | --counts [--about TEXT]]
"""
import argparse
import ast
import collections
import hashlib
import io
import json
import math
import os
import re
import shutil
import sys
import tempfile
import tokenize
import urllib.parse

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
sys.path.insert(0, ROOT)
from tq.claimcheck import functions                # noqa: E402  (standard library only, as is the rest of tq.claimcheck used here)
from tq.claimcheck.prsource import PullRequest     # noqa: E402
from tq.claimcheck.slicer import GitTree           # noqa: E402

SEED = 20261223              # packet ids (--seed)
PERSON_SEED = 20261224       # the person-check subset: fixed here, not an option, so it cannot be chosen after the answers
PERSON_PERCENT = 20
KC2_LINE = 0.7
WHOLE_MODULE_LINES = 300     # a module shorter than this is shown whole when its loading is the difference
DESCRIPTION_CHARS = 12000    # longer descriptions are cut, with a mark
CODE_LINES = 1000            # longer definitions are cut, with a mark
LISTING_LINES = 800          # longer module listings are cut, with a mark
REMOTE = "https://github.com/{repo}"   # where the repositories are fetched from (--remote: a mirror, or a local folder in tests)
FITS = ("yes", "borderline", "no")
STATED = ("yes", "no")

# Words of an agent label that are not the agent's own name (a vendor, or a generic word): "Acme_Code" is named "Acme".
GENERIC = frozenset({"ai", "agent", "bot", "code", "github", "google", "openai"})
# Agent names that are also everyday programming words (a database or pagination cursor): only the capitalized and
# upper-case forms are taken for the name, and the lower-case one only as a mention, a branch prefix or in a host name.
ORDINARY = frozenset({"cursor"})


# --- what reveals the agent in a pull request's text ------------------------------------------------------------------

def bot_login(login):
    """Whether a login is a bot's: a GitHub App ("name[bot]"), or an account named as one ("x-bot", "xyzwbot")."""
    login = str(login or "")
    return login.endswith("[bot]") or bool(re.search(r"(?i)[-_]bot$", login)) or (len(login) >= 8 and login.lower().endswith("bot"))


TRAILER = re.compile(r"(?i)^[\W_]*co-?authored-?by\s*:")
LEADING = re.compile(r"(?i)^[\W_]*(?:requested|triggered|started|initiated|kicked off)\s+by\b")
LINK_TO = re.compile(r"(?i)^[\W_]*link to\b.{0,80}?\b(?:run|session|task|chat|conversation|job|thread)s?\b")
SIGNED = re.compile(r"(?i)(?<![a-z0-9])(?:generated|created|written|authored|made|built|produced|opened|drafted|prepared|submitted|"
                    r"coded|powered)\b(?:\s+\w+){0,2}?\s+(?:with|by|using|via|through)\b")
COMMENT = re.compile(r"<!--.*?(?:-->|\Z)", re.S)
ANCHOR = re.compile(r"<a\b[^>]*?\bhref\s*=\s*[\"']([^\"']*)[\"'][^>]*>.*?</a\s*>", re.I | re.S)
TAG = re.compile(r"<(?:img|source|picture)\b[^>]*>|</picture\s*>", re.I)
MARKDOWN_LINK = re.compile(r"!?\[((?:[^\[\]\n]|\[[^\[\]\n]*\])*)\]\(\s*<?([^\s()<>]+(?:\([^\s()<>]*\)[^\s()<>]*)*)>?"
                           r"(?:\s+(?:\"[^\"]*\"|'[^']*'))?\s*\)")
URL = re.compile(r"https?://[^\s<>\"'`\])]+")
DOMAIN = re.compile(r"(?<![\w@/.-])(?:[A-Za-z0-9-]+\.)+(?:com|ai|io|dev|app|sh|so|google|net|org)\b(?:/[^\s<>\"'`\])]*)?")
RULE = re.compile(r"^\s*(?:-{3,}|\*{3,}|_{3,})\s*$")


class Names:
    """The agent names the frame uses (its agent column) and the bot logins its pull requests were opened from (its
    user column), and how to take them out of a pull request's title and description."""

    def __init__(self, agents=(), logins=()):
        full, short = set(), set()
        for label in agents:
            words = [w for w in re.split(r"[\s_-]+", str(label or "").strip()) if w]
            if len(words) > 1:
                full.add(tuple(words))
            short.update(w for w in words if w.lower() not in GENERIC and len(w) > 2)
        bound = lambda body: rf"(?<![A-Za-z0-9])(?:{body})(?![A-Za-z0-9])"   # noqa: E731
        longest = lambda items: sorted(items, key=lambda w: (-len(w), w))   # noqa: E731
        self.short = longest({w.lower() for w in short})
        patterns = []
        if full:
            patterns.append(re.compile(bound("|".join(r"[\s_-]?".join(map(re.escape, words)) for words in
                                                      sorted(full, key=lambda ws: (-len("".join(ws)), ws)))), re.I))
        plain = [w for w in self.short if w not in ORDINARY]
        if plain:
            patterns.append(re.compile(bound("|".join(map(re.escape, plain))), re.I))
        for word in (w for w in self.short if w in ORDINARY):
            forms = "|".join(map(re.escape, (word.capitalize(), word.upper())))
            patterns.append(re.compile(bound(forms)))
            patterns.append(re.compile(rf"(?<=@){re.escape(word)}(?![A-Za-z0-9])|(?<![\w./-]){re.escape(word)}(?=/[\w-])"))
        self.names = patterns
        logins = longest({str(x) for x in logins if x and bot_login(x)})
        self.logins = re.compile(r"(?<![\w.-])@?(?:" + "|".join(map(re.escape, logins)) + r")(?![\w-])", re.I) if logins else None
        self.tokens = [re.compile(rf"(?<![a-z0-9]){re.escape(w)}(?![a-z0-9])") for w in self.short]

    def named(self, text):
        """Whether `text` holds an agent name or a bot login."""
        return any(p.search(text) for p in self.names) or bool(self.logins and self.logins.search(text))

    def agent_link(self, url):
        """Whether a URL leads to an agent's pages: its host names an agent, or its path does (not for ORDINARY names,
        which a path can hold as a plain word: ?cursor=...)."""
        try:
            parts = urllib.parse.urlsplit(url if "://" in url else "https://" + url)
            host = (parts.hostname or "").lower()
        except ValueError:
            return False
        rest = f"{parts.path}?{parts.query}#{parts.fragment}".lower()
        return any(token.search(host) or (word not in ORDINARY and token.search(rest))
                   for word, token in zip(self.short, self.tokens))

    def links_in(self, text):
        return [m.group(0) for m in URL.finditer(text)] + [m.group(0) for m in DOMAIN.finditer(text)]

    def signature(self, line):
        """Whether a line signs the text as an agent's or a bot's, or only points to an agent's pages."""
        if TRAILER.search(line) or (len(line) <= 160 and (LEADING.search(line) or LINK_TO.search(line))):
            return True
        for match in SIGNED.finditer(line):
            window = line[match.start():match.end() + 80]
            if self.named(window) or any(self.agent_link(url) for url in self.links_in(window)):
                return True
        if not any(self.agent_link(url) for url in self.links_in(line)):
            return False
        rest = self.unlink(line)
        if self.named(rest) and len(rest) <= 200:   # a short line with the agent's name and a link to its pages
            return True
        return not re.sub(r"\[link removed\]|&nbsp;|<[^>]*>|[\W_]", "", rest)   # nothing but links to its pages

    def unlink(self, text):
        """`text` with every link to an agent's pages replaced by "[link removed]"."""
        def anchor(match):
            return "[link removed]" if self.agent_link(match.group(1)) or self.named(match.group(0)) else match.group(0)

        def tag(match):
            return "" if any(self.agent_link(url) for url in self.links_in(match.group(0))) else match.group(0)

        def markdown(match):
            return "[link removed]" if self.agent_link(match.group(2)) else match.group(0)

        def bare(match):
            return "[link removed]" if self.agent_link(match.group(0)) else match.group(0)
        text = ANCHOR.sub(anchor, text)
        text = TAG.sub(tag, text)
        text = MARKDOWN_LINK.sub(markdown, text)
        text = URL.sub(bare, text)
        return DOMAIN.sub(bare, text)

    def rename(self, text):
        """Links to an agent's pages, bot logins and agent names replaced: "[link removed]", "[bot]", "[agent]"."""
        text = self.unlink(text)
        if self.logins is not None:
            text = self.logins.sub("[bot]", text)
        for pattern in self.names:
            text = pattern.sub("[agent]", text)
        return text

    def title(self, text):
        return self.rename(str(text or "")).strip()

    def description(self, text):
        """The description without the agent's name, its signature lines, co-author trailers, links to its sessions and
        HTML comments."""
        text = COMMENT.sub("", str(text or "").replace("\r\n", "\n").replace("\r", "\n"))
        lines = [line.rstrip() for line in text.split("\n") if not self.signature(line)]
        rules = [n for n, line in enumerate(lines) if RULE.match(line)]
        if rules:   # a footer below the last rule whose every line names the agent (its tips or survey) goes with the rule
            tail = [line for line in lines[rules[-1] + 1:] if line.strip()]
            if tail and len(tail) <= 3 and all(self.named(self.unlink(line)) for line in tail):
                lines = lines[:rules[-1]]
        kept = []
        for line in self.rename("\n".join(lines)).split("\n"):
            previous = next((k for k in reversed(kept) if k.strip()), None)
            if RULE.match(line) and previous is not None and RULE.match(previous):
                continue   # two rules with nothing between them: what stood between was removed
            kept.append(line)
        while kept and (not kept[-1].strip() or RULE.match(kept[-1]) or kept[-1].strip() == ">"):
            kept.pop()   # a rule or an empty quote line that only led to what was removed
        return re.sub(r"\n{3,}", "\n\n", "\n".join(kept)).strip("\n")


# --- the frame and the records ----------------------------------------------------------------------------------------

class InputError(Exception):
    """An input this script cannot read (exit status 2)."""


def read_frame(path, ids):
    """({id: {"title", "body"}} for the pull requests in `ids`, agent names, logins) from the frame: a parquet file (read
    with pyarrow, as frame_aidev.py reads it, or else pandas, as run_aidev.py does) or JSON lines with the same columns
    (id, title, body, agent, user)."""
    wanted = {int(i) for i in ids}
    if path.endswith((".jsonl", ".json")):
        with open(path, encoding="utf-8") as handle:
            rows = [json.loads(line) for line in handle if line.strip()]
        texts = {int(r["id"]): r for r in rows if int(r["id"]) in wanted}
        return texts, {r.get("agent") for r in rows} - {None}, {r.get("user") for r in rows} - {None}
    try:
        import pyarrow.parquet as pq
    except ImportError:
        pq = None
    if pq is not None:
        names = set(pq.read_schema(path).names)
        people = pq.read_table(path, columns=[c for c in ("agent", "user") if c in names])
        agents = set(people.column("agent").to_pylist()) if "agent" in names else set()
        users = set(people.column("user").to_pylist()) if "user" in names else set()
        table = pq.read_table(path, columns=[c for c in ("id", "title", "body") if c in names],
                              filters=[("id", "in", sorted(wanted))]) if wanted else None
        texts = {int(r["id"]): r for r in table.to_pylist()} if table is not None else {}
        return texts, agents - {None}, users - {None}
    try:
        import pandas as pd
        people = pd.read_parquet(path, columns=["agent", "user"])
        table = pd.read_parquet(path, columns=["id", "title", "body"], filters=[("id", "in", sorted(wanted))])
    except ImportError as error:
        raise InputError(f"reading a parquet frame needs pyarrow or pandas, and neither can read it here ({error}); "
                         "give a JSON-lines frame or run without --frame (the packets then have no description)")
    texts = {int(r["id"]): r for r in table.to_dict("records")}
    clean = lambda values: {v for v in values if isinstance(v, str)}   # noqa: E731
    return texts, clean(people["agent"]), clean(people["user"])


def read_jsonl(path):
    rows = []
    try:
        with open(path, encoding="utf-8") as handle:
            for number, line in enumerate(handle, 1):
                if line.strip():
                    try:
                        rows.append(json.loads(line))
                    except ValueError as error:
                        raise InputError(f"{path}, line {number}: not JSON ({error})")
    except OSError as error:
        raise InputError(f"cannot read {path}: {error}")
    return rows


def claim_frame_commits():
    """{pull request id: its number of commits} from the study's claim frame, which run_aidev.py fetches by."""
    path = os.path.join(HERE, "data", "claim_frame.jsonl")
    out = {}
    if os.path.exists(path):
        for row in read_jsonl(path):
            if row.get("n_commits"):
                out[int(row["id"])] = int(row["n_commits"])
    return out


def claim_type(record):
    if record.get("claim"):
        return record["claim"]
    sys.path.insert(0, HERE)
    from run_aidev import claim_type as from_title
    return from_title(record.get("title"))


def packet_id(seed, record_id, path, qualname):
    """The first 8 hex digits of sha256 over the seed, the record id and the function as the runner keys it."""
    return hashlib.sha256(f"{seed}\n{record_id}\n{path}::{qualname}".encode("utf-8")).hexdigest()[:8]


LOAD_COMMENT = re.compile(r"\s+# the module of \S+$")


def distinct_key(function):
    """What makes two counterexamples of one pull request one counterexample (one packet, and one in summarize.py's
    distinct count): the same call as the record shows it, without the comment that names the function a module load
    was checked for ("import m  # the module of f"), and the same old and new outcomes.  The functions of a module that
    fails to load all give the same one, as do two functions of one name in different files that differ the same way."""
    counterexample = function.get("counterexample") or {}
    call = LOAD_COMMENT.sub("", str(counterexample.get("call") or "").rstrip())
    return (call, json.dumps(counterexample.get("old"), sort_keys=True, default=repr),
            json.dumps(counterexample.get("new"), sort_keys=True, default=repr))


# --- the code: fetched as run_aidev.py fetches it, and only read -------------------------------------------------------

class FetchError(Exception):
    pass


def has_commit(pr, sha):
    return bool(sha) and pr.git("cat-file", "-e", f"{sha}^{{commit}}").returncode == 0


def checkout(record, work, remote=REMOTE, commits=None):
    """(the fetched PullRequest, the old tree, the new tree) at the record's base and head.  The pull request's own
    history is fetched as run_aidev.py fetches it (prsource.PullRequest: its commits and trees, file contents when first
    read); a base or head that history does not hold is then fetched by its commit id."""
    owner, name = record["repo"].split("/", 1)
    pr = PullRequest(owner, name, int(record["number"]), work, commits=commits)
    try:
        if not os.path.isdir(os.path.join(pr.dir, ".git")):
            os.makedirs(pr.dir, exist_ok=True)
            pr.git("init", "-q", check=True)
            pr.git("remote", "add", "origin", remote.format(repo=record["repo"]), check=True)
            pr.git("config", "extensions.partialClone", "origin")
        wanted = [record.get("base"), record.get("head")]
        if not all(wanted):
            raise FetchError("the record has no base or head commit")
        if not all(has_commit(pr, sha) for sha in wanted):
            pr.fetch()
        for sha in wanted:
            if not has_commit(pr, sha):
                pr.git("fetch", "-q", "--no-tags", "--filter=blob:none", "--depth=1", "origin", sha)
        missing = [sha for sha in wanted if not has_commit(pr, sha)]
        if missing:
            raise FetchError(f"commit {missing[0][:12]} could not be fetched" + (f" ({pr.error})" if pr.error else ""))
    except FetchError:
        pr.remove()
        raise
    except Exception as error:   # git missing, a timeout, a folder that cannot be made
        pr.remove()
        raise FetchError(str(error)[:300])
    return pr, GitTree(pr.dir, record["base"]), GitTree(pr.dir, record["head"])


def parse(source):
    try:
        return ast.parse(source)
    except (SyntaxError, ValueError, RecursionError, MemoryError):
        return None


def header_end(lines, node):
    """The line of the colon that ends a def or class statement's header (its first ':' outside brackets)."""
    text = "\n".join(lines[node.lineno - 1:node.end_lineno]) + "\n"
    depth, started = 0, False
    try:
        for token in tokenize.generate_tokens(io.StringIO(text).readline):
            if token.type == tokenize.NAME and token.string in ("def", "class"):
                started = True
            elif token.type == tokenize.OP and started:
                if token.string in "([{":
                    depth += 1
                elif token.string in ")]}":
                    depth -= 1
                elif token.string == ":" and depth == 0:
                    return node.lineno + token.start[0] - 1
    except (tokenize.TokenError, SyntaxError):
        pass
    return node.lineno


def first_line(node):
    return min([d.lineno for d in getattr(node, "decorator_list", [])] + [node.lineno])


def cut_lines(lines, limit, what):
    if len(lines) <= limit:
        return lines
    return lines[:limit] + [f"# [{len(lines) - limit} more lines of this {what} cut for length]"]


def definition(source, qualname):
    """The function or method `qualname` (functions.definitions' names: "f", "C.m", "C.p.setter") as it stands in
    `source`, decorators included; a method under the header lines of its class and of the classes around it, with a
    comment where other members are left out.  None when the source does not parse or defines no such function."""
    tree = parse(source or "")
    node = functions.definitions(tree).get(qualname) if tree is not None else None
    if node is None:
        return None
    lines = source.splitlines()
    out = []
    classes = functions.classes(tree)
    owner = functions.owner_class(qualname, classes)
    if owner:
        parts = owner.split(".")
        for depth in range(len(parts)):
            cls = classes[".".join(parts[:depth + 1])]
            inner = classes[".".join(parts[:depth + 2])] if depth + 1 < len(parts) else node
            out += lines[first_line(cls) - 1:header_end(lines, cls)]
            if cls.body and cls.body[0] is not inner:
                out.append(" " * inner.col_offset + "# [other members of the class are not shown]")
    out += cut_lines(lines[first_line(node) - 1:node.end_lineno], CODE_LINES, "definition")
    return "\n".join(out)


def numbered(number, line):
    return f"{number:>5} | {line}".rstrip()


def used_at(source, line):
    """The functions of a module whose bodies explain a failure at `line` while it loads: those the innermost
    statement there names (a function it calls: "f"; a class it makes: "C.__init__" and the like)."""
    tree = parse(source or "")
    if tree is None or not line:
        return set()
    around = [node for node in ast.walk(tree) if isinstance(node, ast.stmt)
              and not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef))
              and node.lineno <= line <= (node.end_lineno or node.lineno)]
    if not around:
        return set()
    statement = min(around, key=lambda node: (node.end_lineno or node.lineno) - node.lineno)
    names = {node.id for node in ast.walk(statement) if isinstance(node, ast.Name)}
    out = set()
    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name in names:
            out.add(node.name)
        elif isinstance(node, ast.ClassDef) and node.name in names:
            out.update(f"{node.name}.{method}" for method in ("__new__", "__init__", "__post_init__"))
    return out


def module_listing(source, keep=(), line=None):
    """(text, how): the module numbered line by line, whole when it has fewer than WHOLE_MODULE_LINES lines, else its
    module-level statements with the bodies of functions and methods left out (a numbered gap says which lines),
    except the functions named in `keep` ("f", "C.m") and one whose body holds `line`."""
    lines = source.splitlines()
    if len(lines) < WHOLE_MODULE_LINES:
        return "\n".join(numbered(n, text) for n, text in enumerate(lines, 1)), f"the whole module ({len(lines)} lines)"
    tree = parse(source)
    gaps, whole = {}, []
    if tree is not None:
        def visit(node, prefix):
            for child in ast.iter_child_nodes(node):
                if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    if prefix + child.name in keep or (line and first_line(child) <= line <= child.end_lineno):
                        whole.append(prefix + child.name)   # shown whole: it explains the failure
                        continue
                    end = header_end(lines, child)
                    if child.body and child.body[0].lineno > end and child.end_lineno > end:
                        gaps[end + 1] = (child.end_lineno, child.body[0].col_offset)
                elif isinstance(child, ast.ClassDef):
                    visit(child, f"{prefix}{child.name}.")
                elif isinstance(child, (ast.stmt, ast.excepthandler, getattr(ast, "match_case", ast.excepthandler))):
                    visit(child, prefix)
        visit(tree, "")
    out, number = [], 1
    while number <= len(lines):
        if number in gaps:
            last, indent = gaps[number]
            out.append(f"{'':>5} | {' ' * indent}# [lines {number}-{last}: the body of this function is not shown]")
            number = last + 1
            continue
        out.append(numbered(number, lines[number - 1]))
        number += 1
    if tree is None:
        how = f"the module ({len(lines)} lines; it does not parse, so nothing is left out)"
    else:
        how = f"the module-level statements of the module ({len(lines)} lines), function bodies left out"
        if whole:
            how += f" except those of {', '.join(f'`{name}`' for name in whole)}, which the failing line uses"
    if len(out) > LISTING_LINES:
        out = out[:LISTING_LINES] + [f"{'':>5} | # [{len(out) - LISTING_LINES} more lines of this listing cut for length]"]
    return "\n".join(out), how


def module_file(tree, module, near):
    """The file of `module` ("a.b") in a tree: a.b's .py file or package __init__.py, the one nearest to `near` when
    several match."""
    tails = [module.replace(".", "/") + ".py", module.replace(".", "/") + "/__init__.py"]
    found = [p for p in tree.files() if any(p == t or p.endswith("/" + t) for t in tails)]
    if not found:
        return None

    def shared(path):
        a, b = path.split("/")[:-1], near.split("/")[:-1]
        count = 0
        while count < min(len(a), len(b)) and a[count] == b[count]:
            count += 1
        return count
    return sorted(found, key=lambda p: (p != near, -shared(p), len(p), p))[0]


# --- outcomes, in plain words -----------------------------------------------------------------------------------------

def fence(text, language="text"):
    longest = max((len(run) for run in re.findall(r"`+", text)), default=0)
    mark = "`" * max(3, longest + 1)
    return f"{mark}{language}\n{text}\n{mark}"


def shown(text):
    """Short single-line text inline, anything else in a fenced block."""
    text = str(text)
    if "\n" not in text and "`" not in text and len(text) <= 100 and text.strip() == text and text:
        return f"`{text}`"
    return "\n\n" + fence(text)


def record_cut(text, kept, ellipsis):
    """Whether the engine cut `text` when it wrote the record: it keeps `kept` characters, ending with "..." when it says
    so (`ellipsis`) and silently otherwise."""
    return len(text) >= kept and (text.endswith("...") or not ellipsis)


def cut_note(kept):
    return f"*[cut for length in the record, which keeps only the first {kept} characters]*"


def noted(text, note):
    """A shown text with a note after it: inline after inline text, as a paragraph of its own after a fenced block."""
    if not note:
        return text
    return f"{text}\n\n{note}" if "\n" in text else f"{text} {note}"


def exit_status(code_text):
    """The status a process exits with when SystemExit(code) reaches the top (runtime.exit_status): None is 0, an
    integer (a bool included) is itself, anything else is printed on standard error and gives 1."""
    try:
        code = ast.literal_eval(code_text)
    except (ValueError, SyntaxError, TypeError, MemoryError, RecursionError):
        return 1
    if code is None:
        return 0
    return int(code) if isinstance(code, int) else 1


def exits(outcome):
    return outcome.get("kind") == "raise" and (outcome.get("exit_code") is not None or str(outcome.get("error", "")).endswith("SystemExit"))


PROBE_RAISES = re.compile(r"^value: (.+?) raises .+ in the new version$")
PROBE_AFTER = re.compile(r"^(?:value|mutation): after (.+?), (?:the result|an argument or the instance) differs")


def follow_up(kind):
    """The operation a caller then ran on the result (consequence probes), from the difference's description."""
    match = PROBE_RAISES.match(kind or "") or PROBE_AFTER.match(kind or "")
    return match.group(1) if match else None


def outcome_text(outcome, other, counterexample, module_path=None):
    """Plain words for one version's outcome ((markdown, [what the record cut])): what it returned, raised or how it
    exited, the state afterwards, what it printed on each stream, and its exit status where a version exits."""
    parts, cut = [], []
    kind = outcome.get("kind")
    if counterexample.get("load"):
        if kind == "return":
            parts.append("The module loaded without an error.")
        else:
            where = f" at line {outcome['line']}" if outcome.get("line") else ""
            where += f" of `{module_path}`" if module_path and where else ""
            message = str(outcome.get("message") or "")
            parts.append(noted(f"Loading the module raised `{outcome.get('error')}`{where}, with the message: "
                               f"{shown(message) if message else '(empty)'}",
                               cut_note(200) if record_cut(message, 200, False) else ""))
            if record_cut(message, 200, False):
                cut.append("message")
    elif kind == "return":
        value = str(outcome.get("value"))
        parts.append(noted(f"**Returned:** {shown(value)}", cut_note(397) if record_cut(value, 400, True) else ""))
        if record_cut(value, 400, True):
            cut.append("value")
    elif exits(outcome):
        code = outcome.get("exit_code")
        status = exit_status(code) if code is not None else exit_status(outcome.get("message") or "None")
        words = f"**Exited:** it raised `{outcome.get('error') or 'SystemExit'}`"
        if code is not None:
            words += f" with the code {shown(code)}"
        words += f"; exit status {status}"
        if code is not None and status == 1 and not re.fullmatch(r"-?\d+|True|False", str(code)):
            words += " (a code that is not an integer is printed on standard error when the program exits)"
        parts.append(words + ".")
    elif kind == "raise":
        message = str(outcome.get("message") or "")
        parts.append(noted(f"**Raised** `{outcome.get('error')}` with the message: {shown(message) if message else '(empty)'}",
                           cut_note(200) if record_cut(message, 200, False) else ""))
        if record_cut(message, 200, False):
            cut.append("message")
    elif kind == "timeout":
        parts.append("**Did not finish** within the time limit given to the call; it was stopped.")
    else:
        parts.append(f"No outcome was recorded ({kind}).")
    state = outcome.get("state")
    if state:
        where, _, after = str(state).partition(" = ")
        note = cut_note(157) if record_cut(after, 160, True) else ""
        if note:
            cut.append("state")
        parts.append(noted(f"**Afterwards:** {shown(state)}", note))
        if "<absent>" in str(state):
            parts.append("(`<absent>` means that the name or item does not exist after the call.)")
    if outcome.get("after_probe") is not None:
        op = follow_up(counterexample.get("class"))
        label = f"After the caller then runs `{op}`" if op else "After a follow-up operation on the result"
        after = str(outcome["after_probe"])
        note = cut_note(297) if record_cut(after, 300, True) else ""
        if note:
            cut.append("follow-up")
        parts.append(noted(f"**{label}:** {shown(after)}", note))
    for key, stream in (("printed", "standard output"), ("stderr", "standard error")):
        text = outcome.get(key)
        if text:
            note = cut_note(200) if record_cut(text, 200, False) else ""
            if note:
                cut.append(stream)
            same_words = other.get(key) and other.get(key) != text and str(other.get(key)).split() == text.split()
            parts.append(noted(f"**Printed on {stream}:**\n\n{fence(text.rstrip(chr(10)))}", note)
                         + (f"\n\nExactly, as a Python string: {shown(repr(text))}" if same_words else ""))
        else:
            parts.append(f"Printed nothing on {stream}.")
    if not counterexample.get("load") and (exits(outcome) or exits(other)) and not exits(outcome):
        parts.append("It did not exit (no `SystemExit`).")
    return "\n\n".join(parts), cut


# --- a packet -----------------------------------------------------------------------------------------------------------

def code_section(title, text, language="python"):
    return f"### {title}\n\n{fence(text, language)}"


def packet(pid, record, function, row, names, trees, fetch_error=None, also=()):
    """(the packet's markdown, [what it could not include], [the parts shown as they are that name an agent or a bot:
    code, input, outcomes]).  `also`: the other functions with the same counterexample (see distinct_key), which the
    packet names after the function it shows."""
    missing = []
    counterexample = function.get("counterexample") or {}
    qualname, new_name, path = function["qualname"], function.get("new_qualname") or function["qualname"], function["path"]
    title = names.title(row.get("title") if row and row.get("title") else record.get("title"))
    if row is None:
        description = "*No description is available for this pull request.*"
        missing.append("description (not in the frame, or no frame given)")
    elif not (row.get("body") or "").strip():
        description = "*The pull request has no description.*"
    else:
        text = names.description(row["body"])
        if len(text) > DESCRIPTION_CHARS:
            text = text[:DESCRIPTION_CHARS] + f"\n\n[{len(text) - DESCRIPTION_CHARS} more characters of the description cut for length]"
        description = fence(text) if text.strip() else "*The description holds nothing but what was removed.*"
    out = [f"# Packet {pid}", "",
           "Answer the two questions of the reviewer instructions for this packet alone, from what it shows.", "",
           "## The pull request", "", f"**Title:** {title or '(none)'}", "", "**Description:**", "", description, ""]
    out += ["## The code", ""]
    code_start = len(out)
    old_tree, new_tree = trees if trees else (None, None)
    module_path = None
    if counterexample.get("load"):
        match = re.match(r"import ([\w.]+)", counterexample.get("call") or "")
        module = match.group(1) if match else None
        out.append(f"The difference is that a module fails to load in the new version, so this shows modules rather than "
                   f"one function. The function checked is `{qualname}` in `{path}`.")
        if also:
            out.append("")
            out.append("The same input gave the same outcomes for these functions too: "
                       + ", ".join(f"`{f['qualname']}` in `{f['path']}`" for f in also) + ".")
        out.append("")
        if old_tree is None:
            out.append("*The code could not be fetched.*")
            missing.append(f"code (could not be fetched: {fetch_error})")
        else:
            module_path = module_file(new_tree, module, path) if module else None
            if module_path is None:
                missing.append(f"the file of module {module} (not found in the new version)")
                out.append(f"*The file of the module `{module}` was not found in the new version of the repository.*")
                out.append("")
            files = [p for p in (module_path, path) if p]
            failing = (counterexample.get("new") or {}).get("line")
            keep = used_at(new_tree.read(module_path), failing) if module_path else set()
            for file in dict.fromkeys(files):
                for side, tree, label in (("old", old_tree, "Old version (before the pull request)"),
                                          ("new", new_tree, "New version (after the pull request)")):
                    source = tree.read(file)
                    if source is None:
                        out.append(f"### `{file}`, {label.lower()}\n\n*This version has no such file.*")
                    elif file == module_path:   # the failing line is the new version's
                        listing, how = module_listing(source, keep, failing if side == "new" else None)
                        out.append(f"### `{file}`, {label.lower()}\n\n{how[0].upper() + how[1:]}, numbered:\n\n{fence(listing)}")
                    else:
                        listing, how = module_listing(source)
                        out.append(f"### `{file}`, {label.lower()}\n\n{how[0].upper() + how[1:]}, numbered:\n\n{fence(listing)}")
                    out.append("")
    else:
        renamed = f" (named `{new_name}` in the new version)" if new_name != qualname else ""
        out.append(f"The function `{qualname}`{renamed} in `{path}`.")
        if also:
            out.append("")
            out.append("The same input gave the same outcomes for these functions too, whose code is not shown: "
                       + ", ".join(f"`{f['qualname']}` in `{f['path']}`" for f in also) + ".")
        out.append("")
        if old_tree is None:
            out.append("*The code could not be fetched.*")
            missing.append(f"code (could not be fetched: {fetch_error})")
        else:
            for tree, name, label, side in ((old_tree, qualname, "Old version (before the pull request)", "old"),
                                            (new_tree, new_name, "New version (after the pull request)", "new")):
                text = definition(tree.read(path), name)
                if text is None:
                    out.append(f"### {label}\n\n*`{name}` was not found in `{path}` in this version.*")
                    missing.append(f"{side} code ({name} not found in {path})")
                else:
                    out.append(code_section(label, text))
                out.append("")
            if function.get("change") == "affected":
                out.append("The function's own code did not change; a module-level name it reads did. The module-level "
                           "statements of its file:")
                out.append("")
                for tree, label in ((old_tree, "old version"), (new_tree, "new version")):
                    source = tree.read(path)
                    if source is not None:
                        listing, how = module_listing(source)
                        out.append(f"### `{path}`, {label}\n\n{how[0].upper() + how[1:]}, numbered:\n\n{fence(listing)}")
                        out.append("")
    shown_as_is = {"code": "\n".join(out[code_start:])}
    call = str(counterexample.get("call") or "")
    old, new = counterexample.get("old") or {}, counterexample.get("new") or {}
    old_text, old_cut = outcome_text(old, new, counterexample, module_path)
    new_text, new_cut = outcome_text(new, old, counterexample, module_path)
    out += ["## The input", "", fence(call, "python"), ""]
    if "<probe>" in call + old_text + new_text:
        out += ["`<probe>` stands for a new object made for the check, equal only to itself.", ""]
    if call.rstrip().endswith("# the second call differs"):
        out += ["The outcomes below are those of the last call.", ""]
    out += ["## What each version did", "", "### Old version", "", old_text, "", "### New version", "", new_text, ""]
    shown_as_is.update({"input": call, "outcomes": old_text + "\n" + new_text})
    for side, cut in (("old", old_cut), ("new", new_cut)):
        if cut:
            missing.append(f"{side} outcome: {', '.join(cut)} cut in the record")
    if old_text == new_text:
        missing.append("the two outcomes read the same as recorded: the difference lies in text the record cut or does not keep")
    named = [part for part, text in shown_as_is.items() if names.named(text)]
    return "\n".join(out).rstrip() + "\n", missing, named


def key_entry(record, function, missing, named=(), group=None):
    """The key's entry for a packet: the function it shows, and in "functions" every function it stands for (see
    distinct_key), each with its own tier and caveats; "tier" is the strongest of theirs, which the tally counts."""
    group = group or [function]
    tiers = sorted(f.get("tier") or "B" for f in group)
    return {"record": record["id"], "repo": record.get("repo"), "number": record.get("number"), "path": function["path"],
            "qualname": function["qualname"], "new_qualname": function.get("new_qualname"), "change": function.get("change"),
            "tier": tiers[0], "caveats": function.get("caveats") or [], "claim": claim_type(record),
            "claim_tier": record.get("tier"), "merged": record.get("merged"), "agent": record.get("agent"),
            "missing": missing, "agent_named_in": list(named),
            "functions": [{"path": f["path"], "qualname": f["qualname"], "new_qualname": f.get("new_qualname"),
                           "change": f.get("change"), "tier": f.get("tier"), "caveats": f.get("caveats") or []} for f in group]}


def make_packets(records_path, out_dir, frame=None, work=None, seed=SEED, remote=REMOTE, log=print):
    """Write the packets and the key; returns the key."""
    records = read_jsonl(records_path)
    found = [(r, f) for r in records for f in r.get("functions") or [] if f.get("status") == "counterexample"]
    if frame:
        try:
            texts, agents, logins = read_frame(frame, {r["id"] for r, _ in found})
        except (OSError, ValueError, KeyError) as error:
            raise InputError(f"cannot read the frame {frame}: {error}")
    else:
        texts, agents, logins = {}, set(), set()
    names = Names(agents | {r.get("agent") for r in records if r.get("agent")}, logins)
    commits = claim_frame_commits()
    own_work = work is None
    work = tempfile.mkdtemp(prefix="adjudicate-") if own_work else work
    os.makedirs(work, exist_ok=True)
    os.makedirs(out_dir, exist_ok=True)
    entries = {}
    try:
        by_record = collections.OrderedDict()
        for record, function in found:
            by_record.setdefault(id(record), (record, []))[1].append(function)
        for record, chosen in by_record.values():
            pr, trees, why = None, None, None
            try:
                pr, old_tree, new_tree = checkout(record, work, remote, commits.get(int(record["id"])))
                trees = (old_tree, new_tree)
            except FetchError as error:
                why = str(error)
            try:
                groups = collections.OrderedDict()   # one packet per distinct counterexample (see distinct_key)
                for function in chosen:
                    groups.setdefault(distinct_key(function), []).append(function)
                for group in groups.values():
                    function = group[0]
                    pid = packet_id(seed, record["id"], function["path"], function["qualname"])
                    if pid in entries:
                        raise InputError(f"two packets would get the id {pid} (record {record['id']}, "
                                         f"{function['path']}::{function['qualname']}): is a record there twice?")
                    text, missing, named = packet(pid, record, function, texts.get(int(record["id"])) if frame else None,
                                                  names, trees, why, also=group[1:])
                    if not frame:
                        missing = [m for m in missing if not m.startswith("description")] + ["description (no frame given)"]
                    with open(os.path.join(out_dir, f"{pid}.md"), "w", encoding="utf-8") as handle:
                        handle.write(text)
                    entries[pid] = key_entry(record, function, missing, named, group)
            finally:
                if pr is not None:
                    pr.remove()
    finally:
        if own_work:
            shutil.rmtree(work, ignore_errors=True)
    key = {"about": "The private key of the blind adjudication packets: reviewers never see it.",
           "seed": seed, "records": os.path.basename(records_path),
           "packets": {pid: entries[pid] for pid in sorted(entries)}}
    with open(os.path.join(out_dir, "key.json"), "w", encoding="utf-8") as handle:
        json.dump(key, handle, indent=1)
        handle.write("\n")
    tiers = collections.Counter(e["tier"] for e in entries.values())
    shown = sum(len(e["functions"]) for e in entries.values())
    log(f"{len(entries)} packets in {out_dir} (tier A {tiers.get('A', 0)}, tier B {tiers.get('B', 0)}), one per distinct "
        f"counterexample, for {shown} function(s) with a counterexample; key: key.json")
    for pid, entry in key["packets"].items():
        notes = ([f"could not include: {'; '.join(entry['missing'])}"] if entry["missing"] else []) + \
            ([f"an agent or bot is named in the {', '.join(entry['agent_named_in'])}, shown as is"] if entry["agent_named_in"] else [])
        log(f"  {pid}.md" + "".join(f"  {note}" for note in notes))
    return key


# --- the tally ------------------------------------------------------------------------------------------------------------

def read_answers(path, known):
    """The answers in a file, checked: a known packet, a reviewer label, fits and stated among their answers."""
    answers = []
    for number, answer in enumerate(read_jsonl(path), 1):
        where = f"{path}, answer {number}"
        if not isinstance(answer, dict):
            raise InputError(f"{where}: not a JSON object")
        if answer.get("packet") not in known:
            raise InputError(f"{where}: no packet {answer.get('packet')!r} in the key")
        if not isinstance(answer.get("reviewer"), str) or not answer["reviewer"].strip():
            raise InputError(f"{where}: no reviewer label")
        if answer.get("fits") not in FITS:
            raise InputError(f"{where}: fits must be one of {', '.join(FITS)}, not {answer.get('fits')!r}")
        if answer.get("stated") not in STATED:
            raise InputError(f"{where}: stated must be one of {', '.join(STATED)}, not {answer.get('stated')!r}")
        answers.append(answer)
    return answers


def confirms(answer):
    """A reviewer confirms a counterexample when the input fits the function's evident purpose ("yes"; borderline does
    not count) and the change is neither stated nor plainly required by the stated purpose ("no")."""
    return answer["fits"] == "yes" and answer["stated"] == "no"


def kappa(pairs, categories):
    """(raw agreement, Cohen's kappa or None when every answer is one category) of (first, second) answer pairs."""
    count = len(pairs)
    if not count:
        return None, None
    agree = sum(a == b for a, b in pairs) / count
    first = collections.Counter(a for a, _ in pairs)
    second = collections.Counter(b for _, b in pairs)
    chance = sum(first[c] * second[c] for c in categories) / count ** 2
    return agree, (None if chance >= 1 else (agree - chance) / (1 - chance))


def person_check(ids, seed=PERSON_SEED, percent=PERSON_PERCENT):
    """The ceil(percent%) packets whose sha256(seed + id) sorts first."""
    count = (len(ids) * percent + 99) // 100
    return sorted(ids, key=lambda pid: hashlib.sha256(f"{seed}{pid}".encode("utf-8")).hexdigest())[:count]


def share(count, total):
    return {"count": count, "of": total, "share": round(count / total, 4) if total else None}


def clopper_pearson(count, total, level=0.95):
    """The exact (Clopper-Pearson) interval for count successes in total trials, as [low, high] rounded to 4 places:
    each end is where the binomial tail beyond the count holds (1 - level) / 2, found by bisection, so only the
    standard library is needed.  None when there are no trials."""
    if not total:
        return None
    alpha = (1 - level) / 2

    def pmf(k, p):
        return math.exp(math.lgamma(total + 1) - math.lgamma(k + 1) - math.lgamma(total - k + 1)
                        + k * math.log(p) + (total - k) * math.log1p(-p))

    def solve(too_low):
        low, high = 0.0, 1.0
        for _ in range(80):
            middle = (low + high) / 2
            low, high = (middle, high) if too_low(middle) else (low, middle)
        return (low + high) / 2

    # low end: P(X >= count) = alpha (the tail grows with p); high end: P(X <= count) = alpha (it shrinks with p)
    low = 0.0 if count == 0 else solve(lambda p: sum(pmf(k, p) for k in range(count, total + 1)) < alpha)
    high = 1.0 if count == total else solve(lambda p: sum(pmf(k, p) for k in range(count + 1)) > alpha)
    return [round(low, 4), round(high, 4)]


def tally(key, first, third=()):
    packets = key["packets"]
    answers = {pid: [] for pid in packets}
    for answer in first:
        listed = answers[answer["packet"]]
        if any(a["reviewer"] == answer["reviewer"] for a in listed):
            raise InputError(f"reviewer {answer['reviewer']!r} answered packet {answer['packet']} twice")
        if len(listed) == 2:
            raise InputError(f"packet {answer['packet']} has more than two answers in the first file: a third reviewer's "
                             "answer goes in --third")
        listed.append(answer)
    thirds, ignored = {}, []
    for answer in third:
        pid = answer["packet"]
        if pid in thirds:
            raise InputError(f"packet {pid} has two third answers")
        if any(a["reviewer"] == answer["reviewer"] for a in answers[pid]):
            raise InputError(f"the third answer to packet {pid} comes from reviewer {answer['reviewer']!r}, one of the first two")
        thirds[pid] = answer
    decided, deciding, waiting, short = {}, {}, [], {}
    for pid in packets:
        two = answers[pid]
        if len(two) < 2:
            short[pid] = len(two)
            if pid in thirds:
                ignored.append(pid)
        elif confirms(two[0]) == confirms(two[1]):
            decided[pid], deciding[pid] = confirms(two[0]), two
            if pid in thirds:
                ignored.append(pid)
        elif pid in thirds:
            decided[pid], deciding[pid] = confirms(thirds[pid]), [thirds[pid]]
        else:
            waiting.append(pid)

    def why_not(pid):
        """Why a packet decided as not confirmed is not: by the answers that decided it (the first two when they agree,
        else the third)."""
        given = deciding[pid]
        unfit = [a["fits"] != "yes" for a in given]
        stated = [a["stated"] == "yes" for a in given]
        if all(stated) and not any(unfit):
            return "stated"
        if all(unfit) and not any(stated):
            return "input does not fit"
        if all(unfit) and all(stated):
            return "both"
        return "mixed"

    def confirmed(group):
        by_tier = {}
        for tier in ("A", "B"):
            ids = [pid for pid in group if packets[pid].get("tier") == tier]
            by_tier[tier] = share(sum(decided.get(pid, False) for pid in ids), len(ids))
        by_tier["all"] = share(sum(decided.get(pid, False) for pid in group), len(group))
        return by_tier

    every = list(packets)
    totals = confirmed(every)
    tier_a = [pid for pid in every if packets[pid].get("tier") == "A"]
    open_a = [pid for pid in tier_a if pid not in decided]
    below = totals["A"]["count"] < KC2_LINE * totals["A"]["of"] - 1e-9   # on the counts, not the rounded share
    kc2 = {"tier_A_share": totals["A"]["share"], "line": KC2_LINE,
           "result": "no tier-A packets" if not tier_a else "below the line" if below else "at or above the line",
           "final": not open_a, "tier_A_not_decided": len(open_a)}
    claims = sorted({str(packets[pid].get("claim")) for pid in every})
    pairs = [answers[pid] for pid in every if len(answers[pid]) == 2]
    agreement = {"pairs": len(pairs)}
    for field, categories in (("fits", FITS), ("stated", STATED)):
        raw, value = kappa([(a[field], b[field]) for a, b in pairs], categories)
        agreement[field] = {"agree": sum(a[field] == b[field] for a, b in pairs), "raw": raw, "kappa": value}
    raw, value = kappa([(confirms(a), confirms(b)) for a, b in pairs], (True, False))
    agreement["confirmed"] = {"agree": sum(confirms(a) == confirms(b) for a, b in pairs), "raw": raw, "kappa": value}
    reviewers = sorted({a["reviewer"] for a in first} | {a["reviewer"] for a in third})
    reasons = ("stated", "input does not fit", "both", "mixed")
    not_confirmed = {}
    for tier in ("A", "B"):
        ids = [pid for pid in every if packets[pid].get("tier") == tier and decided.get(pid) is False]
        not_confirmed[tier] = {reason: sum(why_not(pid) == reason for pid in ids) for reason in reasons}
    return {
        "packets": len(every), "answers": len(first), "third_answers": len(third), "reviewers": reviewers,
        "confirmed": totals, "kc2": kc2, "not_confirmed_why": not_confirmed,
        "by_claim_type": {claim: confirmed([pid for pid in every if str(packets[pid].get("claim")) == claim]) for claim in claims},
        "by_merged": {label: confirmed([pid for pid in every if bool(packets[pid].get("merged")) == flag])
                      for label, flag in (("merged", True), ("not merged", False))},
        "not_decided": {"count": len(waiting) + len(short), "needs_third": sorted(waiting),
                        "fewer_than_two_answers": {pid: short[pid] for pid in sorted(short)}},
        "third_answers_ignored": sorted(ignored),
        "agreement": agreement,
        "person_check": {"seed": PERSON_SEED, "percent": PERSON_PERCENT, "packets": person_check(sorted(every))},
    }


def percent(value):
    return "n/a" if value is None else f"{100 * value:.1f}%"


def fraction(item):
    return f"{item['count']}/{item['of']} ({percent(item['share'])})"


def tally_text(result, person_file):
    out = [f"Blind adjudication: {result['packets']} packets, {result['answers']} answers from the first two reviewers, "
           f"{result['third_answers']} third answers; reviewers: {', '.join(result['reviewers']) or 'none'}",
           "", "Confirmed (the input fits the function's evident purpose, \"yes\", and the change is not stated, \"no\"):"]
    for tier, label in (("A", "tier A"), ("B", "tier B"), ("all", "all")):
        item = result["confirmed"][tier]
        out.append(f"  {label:<7} {item['count']:>4} / {item['of']:<4} {percent(item['share'])}")
    kc2 = result["kc2"]
    if kc2["result"] == "no tier-A packets":
        out.append("KC2 compares the tier-A share with 70%: there are no tier-A packets.")
    else:
        final = ("final: every tier-A packet is decided" if kc2["final"] else
                 f"not final: {kc2['tier_A_not_decided']} tier-A packets are not decided yet and count as not confirmed")
        out.append(f"KC2 compares the tier-A share with 70%: {percent(kc2['tier_A_share'])}, {kc2['result']} ({final}).")
    out += ["", "Decided as not confirmed, by why (the answers that decided it: the change is stated or plainly required, the "
            "input does not fit, both, or the answers differ in why):"]
    for tier in ("A", "B"):
        item = result["not_confirmed_why"][tier]
        out.append(f"  tier {tier}  " + "   ".join(f"{reason} {count}" for reason, count in item.items()))
    for title, groups in (("By claim type:", result["by_claim_type"]), ("By merged:", result["by_merged"])):
        out += ["", title]
        for label, item in groups.items():
            out.append(f"  {label:<11} tier A {fraction(item['A'])}   tier B {fraction(item['B'])}   all {fraction(item['all'])}")
    waiting = result["not_decided"]
    out += ["", f"Not decided, so counted as not confirmed: {waiting['count']}"]
    out.append(f"  still needing a third answer (the first two confirmations differ): {', '.join(waiting['needs_third']) or 'none'}")
    short = waiting["fewer_than_two_answers"]
    out.append("  with fewer than two answers: " + (", ".join(f"{pid} ({n} answer{'s' if n != 1 else ''})" for pid, n in short.items()) or "none"))
    if result["third_answers_ignored"]:
        out.append(f"  third answers not used (the packet needed none, or lacks its first two): {', '.join(result['third_answers_ignored'])}")
    agreement = result["agreement"]
    out += ["", f"Agreement of the first two answers ({agreement['pairs']} packets with two):"]
    for field in ("fits", "stated", "confirmed"):
        item = agreement[field]
        value = "n/a" if item["kappa"] is None else f"{item['kappa']:.2f}"
        out.append(f"  {field:<9} raw {percent(item['raw'])} ({item['agree']}/{agreement['pairs']})   Cohen's kappa {value}")
    check = result["person_check"]
    out += ["", f"Person check ({check['percent']}%, fixed seed {check['seed']}): {len(check['packets'])} packets, written to {person_file}",
            "  " + (" ".join(check["packets"]) or "none")]
    return "\n".join(out)


def counts(result, about=None):
    """The tally as it can be committed: counts, shares and their 95% Clopper-Pearson intervals; packets are counted,
    never named."""
    def with_interval(group):
        return {tier: dict(item, interval_95=clopper_pearson(item["count"], item["of"])) for tier, item in group.items()}

    waiting = result["not_decided"]
    return {
        "about": about, "packets": result["packets"], "answers": result["answers"],
        "third_answers": result["third_answers"], "reviewers": result["reviewers"],
        "confirmed": with_interval(result["confirmed"]), "kc2": result["kc2"],
        "not_confirmed_why": result["not_confirmed_why"],
        "by_claim_type": {claim: with_interval(group) for claim, group in result["by_claim_type"].items()},
        "by_merged": {label: with_interval(group) for label, group in result["by_merged"].items()},
        "not_decided": {"count": waiting["count"], "needs_third": len(waiting["needs_third"]),
                        "fewer_than_two_answers": len(waiting["fewer_than_two_answers"])},
        "third_answers_ignored": len(result["third_answers_ignored"]),
        "agreement": result["agreement"],
        "person_check": {"seed": result["person_check"]["seed"], "percent": result["person_check"]["percent"],
                         "packets": len(result["person_check"]["packets"])},
    }


def run_tally(key_path, answers_path, third_path=None, as_json=False, out=None, as_counts=False, about=None):
    try:
        with open(key_path, encoding="utf-8") as handle:
            key = json.load(handle)
    except (OSError, ValueError) as error:
        raise InputError(f"cannot read the key {key_path}: {error}")
    if not isinstance(key, dict) or not isinstance(key.get("packets"), dict):
        raise InputError(f"{key_path} is not a packet key (no packets)")
    known = set(key["packets"])
    result = tally(key, read_answers(answers_path, known), read_answers(third_path, known) if third_path else [])
    person_file = os.path.join(os.path.dirname(os.path.abspath(answers_path)), "person_check.txt")
    with open(person_file, "w", encoding="utf-8") as handle:
        handle.write("".join(f"{pid}\n" for pid in result["person_check"]["packets"]))
    if as_counts:
        print(json.dumps(counts(result, about), indent=1), file=out or sys.stdout)
        return result
    result["person_check"]["file"] = person_file
    print(json.dumps(result, indent=1) if as_json else tally_text(result, person_file), file=out or sys.stdout)
    return result


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    commands = parser.add_subparsers(dest="command", required=True)
    make = commands.add_parser("packets", help="write blind packets and the private key")
    make.add_argument("records")
    make.add_argument("out_dir")
    make.add_argument("--frame", help="the frame: AIDev's pull_request.parquet (or JSON lines with id, title, body, agent, user)")
    make.add_argument("--work", help="a folder for the git fetches (default: a temporary one, removed afterwards)")
    make.add_argument("--seed", type=int, default=SEED)
    make.add_argument("--remote", default=REMOTE, help="where to fetch a repository from; {repo} is owner/name")
    count = commands.add_parser("tally", help="decide and count the reviewers' answers")
    count.add_argument("key")
    count.add_argument("answers")
    count.add_argument("--third")
    shown = count.add_mutually_exclusive_group()
    shown.add_argument("--json", action="store_true", help="everything as JSON, packet ids included")
    shown.add_argument("--counts", action="store_true", help="what can be committed: counts with 95%% intervals, no packet ids")
    count.add_argument("--about", help="with --counts: how the answers were made, recorded in the output")
    args = parser.parse_args(argv)
    if args.command == "tally" and args.about is not None and not args.counts:
        parser.error("--about goes with --counts")
    try:
        if args.command == "packets":
            make_packets(args.records, args.out_dir, frame=args.frame, work=args.work, seed=args.seed, remote=args.remote)
        else:
            run_tally(args.key, args.answers, args.third, args.json, as_counts=args.counts, about=args.about)
    except InputError as error:
        print(f"adjudicate.py: {error}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
