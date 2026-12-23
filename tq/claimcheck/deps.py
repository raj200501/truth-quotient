"""What a project's code needs installed, found without running any of its code.

The GitHub Action (action.py) and the agent-PR study's runner (research/studies/claim_check/run_aidev.py)
use this to choose what to install before a check, so that code which uses packages runs for real
(inside the sandbox) instead of against stand-ins.

What a project declares (`declared`): a requirements file (REQUIREMENTS); else the dependencies listed
in pyproject.toml (or the requirements files that `[tool.setuptools.dynamic]` names for them); else
the `install_requires` that setup.py passes to setup(), read with `ast` and never run: a literal list
or tuple of strings, a name bound to one, or the lines of a requirements file that it reads from a
constant path inside the project (`open("requirements.txt").read().splitlines()`, a `Path` read, a
function of setup.py's that reads the file it is given); else `[options] install_requires` in
setup.cfg.  Everything else there (extras, dependency_links, values computed in other ways) is left
out, and the result says what was left out and why.

What its code imports and nobody declared (`infer`): the modules that the changed Python files import,
and transitively the project's own modules that they import (at most MAX_FILES files, as they are at
the base commit), less the standard library, the project's own modules wherever they sit in the tree,
names that are usually a project's own module (USUALLY_LOCAL), and modules already installed.  Each
module left is mapped to the distribution that provides it (DISTRIBUTIONS for names that differ from
their distribution, NAMESPACES for packages such as azure.* and google.cloud.*, else the same name) and
kept only when that distribution is among the most-downloaded projects on PyPI
(data/top_pypi_projects.txt): a name outside that list could be anybody's package.

Installing is up to the callers: from wheels only (`install_wheels` leaves out what has none), so that
no package's code runs while it is installed, into a folder that only the sandbox imports, in two groups
(`stages`): what the changed files import themselves, then the rest.
"""
import ast
import configparser
import functools
import os
import posixpath
import re
from collections import deque

from .slicer import SKIP_DIRS, STDLIB, Resolver, Tree, absolute_module, dynamic_import

REQUIREMENTS = ("requirements.txt", "requirements/base.txt", "requirements/main.txt", "requirements/prod.txt")
TOP_PROJECTS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "top_pypi_projects.txt")
MAX_FILES = 300              # files whose imports are read: the changed ones, then the project's modules they import
MAX_INFERRED = 50            # distributions installed for imports nobody declared, those imported nearest first
MAX_SOURCE = 2_000_000       # bytes: a larger file is not read
RETRY_ROUNDS = 25            # joint installs retried without a requirement pip named as having no wheel
RESUME_RETRIES = 5           # a large download cut off by the network resumes instead of failing the install

# Modules whose distribution has another name.  The first group is the usual list; each one after it was
# added because the project that has the module's own name on PyPI is missing, a placeholder, or another
# library (PyPI's `jwt`, `bson`, `whisper` and `umap` are not the libraries those imports mean).
DISTRIBUTIONS = {
    "PIL": "pillow", "yaml": "pyyaml", "sklearn": "scikit-learn", "cv2": "opencv-python-headless",
    "bs4": "beautifulsoup4", "dateutil": "python-dateutil", "Crypto": "pycryptodome", "jwt": "pyjwt",
    "dotenv": "python-dotenv", "google.protobuf": "protobuf", "attr": "attrs", "OpenSSL": "pyopenssl",
    "git": "gitpython", "zmq": "pyzmq", "skimage": "scikit-image", "fitz": "pymupdf", "magic": "python-magic",
    "serial": "pyserial", "docx": "python-docx", "pptx": "python-pptx", "multipart": "python-multipart",
    "slugify": "python-slugify", "jose": "python-jose", "psycopg2": "psycopg2-binary", "MySQLdb": "mysqlclient",
    "telegram": "python-telegram-bot", "pkg_resources": "setuptools",

    "Cryptodome": "pycryptodomex", "Bio": "biopython", "nacl": "pynacl", "websocket": "websocket-client",
    "socketio": "python-socketio", "engineio": "python-engineio", "kafka": "kafka-python", "dns": "dnspython",
    "OpenGL": "pyopengl", "github": "pygithub", "gitlab": "python-gitlab", "faiss": "faiss-cpu", "umap": "umap-learn",
    "usb": "pyusb", "Xlib": "python-xlib", "paho": "paho-mqtt", "bson": "pymongo", "gridfs": "pymongo",
    "grpc": "grpcio", "grpc_tools": "grpcio-tools", "grpc_status": "grpcio-status", "grpc_reflection": "grpcio-reflection",
    "grpc_health": "grpcio-health-checking", "googleapiclient": "google-api-python-client",
    "apiclient": "google-api-python-client", "google.auth": "google-auth", "google.oauth2": "google-auth",
    "google.api": "googleapis-common-protos", "google.rpc": "googleapis-common-protos",
    "google.type": "googleapis-common-protos", "google.longrunning": "googleapis-common-protos",
    "google.iam": "grpc-google-iam-v1", "mpl_toolkits": "matplotlib", "pylab": "matplotlib",
    "rest_framework": "djangorestframework", "corsheaders": "django-cors-headers", "django_filters": "django-filter",
    "debug_toolbar": "django-debug-toolbar", "environ": "django-environ", "decouple": "python-decouple",
    "crispy_forms": "django-crispy-forms", "storages": "django-storages", "opensearchpy": "opensearch-py",
    "osgeo": "gdal", "cairo": "pycairo", "pyximport": "cython", "pdfminer": "pdfminer.six",
    "speech_recognition": "speechrecognition", "telebot": "pytelegrambotapi", "discord": "discord.py",
    "gi": "pygobject", "ffmpeg": "ffmpeg-python", "whisper": "openai-whisper", "hydra": "hydra-core",
    "absl": "absl-py", "whois": "python-whois", "nmap": "python-nmap", "readability": "readability-lxml",
    "newspaper": "newspaper3k", "ldap": "python-ldap", "snappy": "python-snappy", "jenkins": "python-jenkins",
    "opentelemetry": "opentelemetry-api", "mysql.connector": "mysql-connector-python", "argon2": "argon2-cffi",
    "community": "python-louvain", "slack": "slackclient", "weaviate": "weaviate-client", "fpdf": "fpdf2",
    "tortoise": "tortoise-orm", "strawberry": "strawberry-graphql", "can": "python-can", "factory": "factory-boy",
    "vcr": "vcrpy", "llama_cpp": "llama-cpp-python", "past": "future",
}
# Namespace packages, split among distributions named after the module path (azure.storage.blob comes from
# azure-storage-blob): the longest such name on the list wins, with at least this many parts, so that the bare
# namespace (the deprecated `azure` meta-package) is never installed.
NAMESPACES = {"azure": 2, "google": 2, "google.cloud": 3, "opentelemetry": 2, "zope": 2, "jaraco": 2,
              "backports": 2, "sphinxcontrib": 2, "ruamel": 2, "oslo": 2}
# Names that are usually a project's own module (a config.py kept out of git, a generated file) even when a
# project of that name is on PyPI: never installed on a guess.
USUALLY_LOCAL = frozenset("""
    api app apps asgi auth base cache cli client common conf config configs const constants core credentials crypto
    data database dataset db decorators env envs environment errors events exceptions extensions fixtures handlers
    helper helpers keys lib llm local local_settings log logger main manage middleware misc model models modules plugins
    private resources result routes run schemas scripts secret secrets security server services settings shared signals
    src static storage tasks templates test tests tool tools ui urls util utils version views web worker wsgi
""".split())
TYPE_CHECKING = {"TYPE_CHECKING"}


def canonical(name):
    """A project name normalized as in PEP 503 (`Typing_Extensions` -> `typing-extensions`)."""
    return re.sub(r"[-_.]+", "-", name).lower()


@functools.lru_cache(maxsize=4)
def top_projects(path=TOP_PROJECTS):
    """The most-downloaded PyPI projects (normalized names) from the vendored list."""
    with open(path, encoding="utf-8") as handle:
        return frozenset(canonical(line.strip()) for line in handle if line.strip() and not line.startswith("#"))


def scrub(text):
    """Text for a report with the credentials in any URL (https://user:token@host) hidden, as pip hides them."""
    return re.sub(r"(?<=://)[^/\s@]+@", "****@", text)


def failure_line(output):
    """The line of a failed install's output that says why: the last pip error, else the last line that
    is not one of pip's notices."""
    lines = [line.strip() for line in output.splitlines() if line.strip() and not line.strip().startswith("[notice]")]
    errors = [line for line in lines if line.startswith("ERROR:")]
    return scrub((errors or lines or [""])[-1])[:200]


# --- what a project declares ------------------------------------------------------------------------------------

def pyproject(root):
    """The parsed pyproject.toml at the root, or None."""
    path = os.path.join(root, "pyproject.toml")
    if not os.path.isfile(path):
        return None
    import tomllib
    try:
        with open(path, "rb") as handle:
            return tomllib.loads(handle.read().removeprefix(b"\xef\xbb\xbf").decode("utf-8"))
    except (OSError, ValueError, RecursionError):   # TOMLDecodeError and UnicodeDecodeError are ValueErrors
        return None


def inside(root, path):
    """`path` (relative to the project root) if it names a file inside the project, else None."""
    if not isinstance(path, str) or not path or os.path.isabs(path) or "\0" in path:
        return None
    real_root = os.path.realpath(root)
    full = os.path.realpath(os.path.join(real_root, path))
    if not full.startswith(real_root + os.sep) or not os.path.isfile(full):
        return None
    return os.path.relpath(full, real_root).replace(os.sep, "/")


def declared(root):
    """What the project at `root` declares, in the order `install: auto` takes it:
    {"source": the file that declares it (None: nothing found), "items": [("req", requirement) | ("file", path
    of a requirements file inside the project)], "left_out": [what was left out, and why], "complete": whether
    the dependencies were read in full (extras and links do not count), "build": whether the project declares a
    build (setup.py, setup.cfg or a pyproject.toml build system)}.  Nothing here runs the project's code."""
    data = pyproject(root) or {}
    build = "build-system" in data or any(os.path.isfile(os.path.join(root, n)) for n in ("setup.py", "setup.cfg"))

    def result(source, items=(), left_out=(), complete=True):
        return {"source": source, "items": list(items), "left_out": list(left_out), "complete": complete, "build": build}

    for name in REQUIREMENTS:
        if os.path.isfile(os.path.join(root, name)):
            return result(name, [("file", name)])
    project = data.get("project") if isinstance(data.get("project"), dict) else None
    dynamic = (project or {}).get("dynamic") if isinstance((project or {}).get("dynamic"), list) else []
    dependencies = (project or {}).get("dependencies")
    if isinstance(dependencies, list) and "dependencies" not in dynamic:
        return result("pyproject.toml", [("req", d.strip()) for d in dependencies if isinstance(d, str) and d.strip()])
    if "dependencies" in dynamic:
        tool = data.get("tool") if isinstance(data.get("tool"), dict) else {}
        listed = ((tool.get("setuptools") or {}).get("dynamic") or {}) if isinstance(tool.get("setuptools"), dict) else {}
        listed = listed.get("dependencies") if isinstance(listed, dict) else None
        files = listed.get("file") if isinstance(listed, dict) else None
        files = [files] if isinstance(files, str) else files
        if isinstance(files, list) and files and all(isinstance(f, str) for f in files):
            items, left_out = [], []
            for name in files:
                found = inside(root, name)
                if found:
                    items.append(("file", found))
                else:
                    left_out.append(f"pyproject.toml dependencies file {name[:80]}: not a file inside the project")
            return result("pyproject.toml", items, left_out, complete=not left_out)
    setup = read_setup_py(root) if os.path.isfile(os.path.join(root, "setup.py")) else None
    if setup is not None and (setup["found"] or not setup["complete"]):
        return result("setup.py", setup["items"], setup["left_out"], setup["complete"])
    config = read_setup_cfg(root) if os.path.isfile(os.path.join(root, "setup.cfg")) else None
    if config is not None and (config["found"] or not config["complete"]):
        return result("setup.cfg", config["items"], (setup or {}).get("left_out", []) + config["left_out"],
                      config["complete"])
    left_out = (setup or {}).get("left_out", []) + (config or {}).get("left_out", [])
    if "dependencies" in dynamic:
        # The build works them out (setuptools from setup.py, or another backend from its own settings).
        return result(None, (), left_out + ["pyproject.toml: the dependencies are dynamic and the reader did not find "
                                            "where they come from"], complete=False)
    if "build-system" in data and project is None and setup is None and config is None:
        # A build backend that keeps its dependencies in its own table ([tool.poetry], say): not read.
        return result(None, (), left_out + ["pyproject.toml declares a build but no dependency list the reader "
                                            "follows"], complete=False)
    return result(None, (), left_out)


def read_setup_cfg(root):
    """{"found", "items", "left_out", "complete"} for `[options] install_requires` in setup.cfg (configparser;
    a `file:` line names requirements files, as setuptools allows)."""
    config = configparser.ConfigParser(interpolation=None)
    out = {"found": False, "items": [], "left_out": [], "complete": True}
    try:
        config.read(os.path.join(root, "setup.cfg"), encoding="utf-8-sig")
        value = config.get("options", "install_requires", fallback=None)
        extras = config.options("options.extras_require") if config.has_section("options.extras_require") else []
        links = config.get("options", "dependency_links", fallback=None)
    except (configparser.Error, OSError, ValueError) as error:
        out["left_out"].append(f"setup.cfg could not be read ({type(error).__name__})")
        out["complete"] = False
        return out
    if extras:
        out["left_out"].append("setup.cfg extras_require (extras are not installed): " + ", ".join(sorted(extras))[:100])
    if links and links.strip():
        out["left_out"].append("setup.cfg dependency_links (links are not followed)")
    if value is None:
        return out
    out["found"] = True
    for line in value.splitlines():
        line = line.strip()
        if not line or line.startswith(("#", ";")):
            continue
        if line.startswith("file:"):
            for name in (part.strip() for part in line[5:].split(",")):
                found = inside(root, name)
                if found:
                    out["items"].append(("file", found))
                else:
                    out["left_out"].append(f"setup.cfg install_requires file: {name[:80]}: not a file inside the project")
                    out["complete"] = False
        else:
            out["items"].append(("req", line))
    return out


class _Computed(Exception):
    """A value that setup.py computes in a way the reader does not follow."""


OPENERS = {"open", "io.open", "codecs.open"}
LINE_METHODS = {"read", "read_text", "readlines", "splitlines", "split", "strip", "rstrip", "lstrip", "decode",
                "replace", "lower"}
READS = {"read", "read_text", "readlines"}
WRAPPERS = {"list", "tuple", "sorted", "set", "frozenset"}
MUTATORS = {"append", "extend", "insert", "remove", "pop", "clear", "sort", "reverse", "update", "add", "discard",
            "setdefault", "__setitem__", "__delitem__", "__iadd__"}
# Calls that never change a list they are given; any other call might (a helper that appends platform extras).
PURE = {"len", "list", "tuple", "sorted", "set", "frozenset", "str", "repr", "print", "isinstance", "any", "all",
        "enumerate", "zip", "map", "filter", "min", "max", "sum", "reversed", "iter", "dict", "bool", "setup"}
MUTABLE = (ast.List, ast.Set, ast.Dict, ast.ListComp, ast.SetComp, ast.DictComp)
_IMPORTED = object()


def dotted(node):
    """`os.path.join` for the expression os.path.join, None for anything that is not a chain of names."""
    parts = []
    while isinstance(node, ast.Attribute):
        parts.insert(0, node.attr)
        node = node.value
    if isinstance(node, ast.Name):
        return ".".join([node.id] + parts)
    return None


def _show(node):
    try:
        return ast.unparse(node)[:80]
    except Exception:   # an unusual tree: the note says less, nothing fails
        return type(node).__name__


class _Scope:
    """Names a body binds (module level, or a function's own), seen through if/with/try blocks; a name bound in a
    loop, bound by unpacking or changed after it is bound (append, +=, item assignment) counts as computed."""

    def __init__(self, body, params=None):
        self.values = {}
        self.changed = set()
        self.passed = set()          # names handed to a call that might change what they hold
        self.functions = {}
        self.star = False            # `from module import *` can bind any name
        self.params = dict(params or {})
        self._walk(body, loop=False)
        for function in self.functions.values():
            # A function of this body that declares a name global can rebind it whenever it is called.
            for node in ast.walk(function):
                if isinstance(node, ast.Global):
                    self.changed.update(node.names)

    def _bind(self, name, value, loop):
        if loop:
            self.changed.add(name)
        else:
            self.values.setdefault(name, []).append(value)

    def _changes(self, node):
        for sub in ast.walk(node):
            if isinstance(sub, ast.Call) and isinstance(sub.func, ast.Attribute) and sub.func.attr in MUTATORS:
                root = sub.func.value
                if isinstance(root, ast.Name):
                    self.changed.add(root.id)
            elif isinstance(sub, ast.NamedExpr) and isinstance(sub.target, ast.Name):
                self.changed.add(sub.target.id)
            if isinstance(sub, ast.Call) and (dotted(sub.func) or "").rpartition(".")[2] not in PURE:
                for argument in [*sub.args, *(k.value for k in sub.keywords)]:
                    argument = argument.value if isinstance(argument, ast.Starred) else argument
                    if isinstance(argument, ast.Name):
                        self.passed.add(argument.id)

    def _walk(self, body, loop):
        for statement in body:
            if isinstance(statement, (ast.FunctionDef, ast.AsyncFunctionDef)):
                self.functions.setdefault(statement.name, statement)
                continue
            if isinstance(statement, ast.ClassDef):
                continue
            if isinstance(statement, ast.Assign):
                for target in statement.targets:
                    if isinstance(target, ast.Name):
                        self._bind(target.id, statement.value, loop)
                    else:
                        for sub in ast.walk(target):
                            if isinstance(sub, ast.Name):
                                self.changed.add(sub.id)
                self._changes(statement.value)
            elif isinstance(statement, ast.AnnAssign):
                if isinstance(statement.target, ast.Name) and statement.value is not None:
                    self._bind(statement.target.id, statement.value, loop)
            elif isinstance(statement, (ast.AugAssign, ast.Delete)):
                for target in ([statement.target] if isinstance(statement, ast.AugAssign) else statement.targets):
                    for sub in ast.walk(target):
                        if isinstance(sub, ast.Name):
                            self.changed.add(sub.id)
            elif isinstance(statement, (ast.Import, ast.ImportFrom)):
                for alias in statement.names:
                    if alias.name == "*":
                        self.star = True
                    else:
                        self._bind(alias.asname or alias.name.split(".")[0], _IMPORTED, loop)
            elif isinstance(statement, (ast.With, ast.AsyncWith)):
                for item in statement.items:
                    if isinstance(item.optional_vars, ast.Name):
                        self._bind(item.optional_vars.id, item.context_expr, loop)
                self._walk(statement.body, loop)
            elif isinstance(statement, ast.If):
                self._changes(statement.test)
                self._walk(statement.body, loop)
                self._walk(statement.orelse, loop)
            elif isinstance(statement, (ast.Try, getattr(ast, "TryStar", ast.Try))):
                self._walk(statement.body, loop)
                for handler in statement.handlers:
                    if handler.name:
                        self.changed.add(handler.name)
                    self._walk(handler.body, loop)
                self._walk(statement.orelse, loop)
                self._walk(statement.finalbody, loop)
            elif isinstance(statement, (ast.For, ast.AsyncFor, ast.While)):
                if not isinstance(statement, ast.While):
                    for sub in ast.walk(statement.target):
                        if isinstance(sub, ast.Name):
                            self.changed.add(sub.id)
                self._walk(statement.body, True)
                self._walk(statement.orelse, True)
            elif isinstance(statement, ast.Match):
                self._changes(statement.subject)
                for case in statement.cases:
                    for sub in ast.walk(case.pattern):
                        for name in (getattr(sub, "name", None), getattr(sub, "rest", None)):
                            if isinstance(name, str):
                                self.changed.add(name)
                    self._walk(case.body, loop)
            elif isinstance(statement, ast.Expr):
                self._changes(statement.value)
            elif isinstance(statement, (ast.Return, ast.Raise, ast.Assert)):
                for child in ast.iter_child_nodes(statement):
                    self._changes(child)


class _SetupPy:
    """setup.py's install_requires, read with ast (never run)."""

    def __init__(self, root, module):
        self.root = root
        self.module = _Scope(module.body)
        self.tree = module

    def lookup(self, name, scopes):
        for scope in scopes:
            if name in scope.params:
                return scope.params[name]
            if name in scope.changed:
                raise _Computed(f"{name} is changed after it is bound, or bound in a loop")
            if scope.star:
                raise _Computed(f"setup.py imports * from a module, which could bind {name}")
            values = scope.values.get(name)
            if values:
                if len(values) > 1:
                    raise _Computed(f"{name} is bound more than once")
                if values[0] is _IMPORTED:
                    raise _Computed(f"{name} is imported from elsewhere")
                mutable = isinstance(values[0], MUTABLE) or (
                    isinstance(values[0], ast.Call) and dotted(values[0].func) in ("list", "set", "dict"))
                if mutable and name in scope.passed:
                    raise _Computed(f"{name} is passed to a function that could change it")
                return values[0]
        raise _Computed(f"{name} is not bound in setup.py")

    def requirements(self, node, scopes, depth=0):
        """([("req", text) | ("file", path)], [left-out notes]) for an install_requires value; raises _Computed."""
        if depth > 30:
            raise _Computed("the value is nested too deeply")
        if isinstance(node, ast.Constant) and isinstance(node.value, str):
            return [("req", line.strip()) for line in node.value.splitlines()
                    if line.strip() and not line.strip().startswith("#")], []
        if isinstance(node, (ast.List, ast.Tuple)):
            items, notes = [], []
            for element in node.elts:
                if isinstance(element, ast.Constant) and isinstance(element.value, str):
                    if element.value.strip():
                        items.append(("req", element.value.strip()))
                elif isinstance(element, ast.Starred):
                    try:
                        more, why = self.requirements(element.value, scopes, depth + 1)
                    except _Computed as error:
                        notes.append(f"{_show(element)}: {error}")
                        continue
                    items += more
                    notes += why
                else:
                    notes.append(f"{_show(element)}: an item that is not a string literal")
            return items, notes
        if isinstance(node, ast.Name):
            return self.requirements(self.lookup(node.id, scopes), scopes, depth + 1)
        if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Add):
            left, left_notes = self.requirements(node.left, scopes, depth + 1)
            right, right_notes = self.requirements(node.right, scopes, depth + 1)
            return left + right, left_notes + right_notes
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id in WRAPPERS \
                and len(node.args) == 1 and not node.keywords:
            try:
                return self.requirements(node.args[0], scopes, depth + 1)
            except _Computed:
                pass
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id in self.module.functions:
            kind, value = self.function_value(self.module.functions[node.func.id], node, scopes, depth + 1)
            return value if kind == "items" else ([("file", value)], [])
        path = self.file_read(node, scopes, depth + 1)
        if path is not None:
            return [("file", path)], []
        raise _Computed("computed in a way the reader does not follow")

    def file_read(self, node, scopes, depth):
        """The project-relative path of the one requirements file whose lines `node` reads (with line splitting,
        stripping and filtering around it), or None if it reads no file; raises _Computed for a file it cannot name."""
        read = False
        for _ in range(40):
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr in LINE_METHODS:
                read = read or node.func.attr in READS
                node = node.func.value
            elif isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id in WRAPPERS and len(node.args) == 1:
                node = node.args[0]
            elif isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id in ("filter", "map") \
                    and len(node.args) == 2:
                node = node.args[1]
            elif isinstance(node, (ast.ListComp, ast.GeneratorExp, ast.SetComp)) and len(node.generators) == 1:
                node = node.generators[0].iter
            elif isinstance(node, ast.Name):
                try:
                    node = self.lookup(node.id, scopes)
                except _Computed:
                    return None
            else:
                break
        if isinstance(node, ast.Call) and dotted(node.func) in OPENERS:
            target = node.args[0] if node.args else next((k.value for k in node.keywords if k.arg == "file"), None)
            if target is None:
                return None
            return self.checked(self.path(target, scopes))
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr == "open":
            return self.checked(self.path(node.func.value, scopes))
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id in self.module.functions:
            kind, value = self.function_value(self.module.functions[node.func.id], node, scopes, depth)
            if kind != "file":
                raise _Computed(f"{node.func.id}() returns a list, not the lines of a file")
            return value
        if read and isinstance(node, (ast.Call, ast.BinOp, ast.Attribute, ast.Constant, ast.JoinedStr)):
            try:
                path = self.path(node, scopes)
            except _Computed:
                return None
            return self.checked(path)
        return None

    def function_value(self, function, call, scopes, depth):
        """("file", path) or ("items", (items, notes)) for a call of one of setup.py's own functions: one that opens
        a single file, named by its parameters (and the module's names), reads that file; one whose body only
        returns a value gives that value's requirements.  Raises _Computed for anything else."""
        if depth > 30:
            raise _Computed("the value is nested too deeply")
        arguments = function.args
        given = list(call.args)
        if any(isinstance(a, ast.Starred) for a in given) or any(k.arg is None for k in call.keywords):
            raise _Computed(f"{function.name}() is called with unpacked arguments")

        def bound(node):
            # An argument is a value of the caller's scope: a path is worked out there.
            try:
                return ast.Constant(self.path(node, scopes, depth + 1))
            except _Computed:
                return node

        positional = arguments.posonlyargs + arguments.args
        names = [a.arg for a in positional]
        params = dict(zip(names[len(names) - len(arguments.defaults):], arguments.defaults))
        params.update({a.arg: d for a, d in zip(arguments.kwonlyargs, arguments.kw_defaults) if d is not None})
        params.update({name: bound(node) for name, node in zip(names, given)})
        if arguments.vararg is not None:
            params[arguments.vararg.arg] = ast.List(elts=[bound(node) for node in given[len(names):]], ctx=ast.Load())
        elif len(given) > len(names):
            raise _Computed(f"{function.name}() is called with more arguments than it takes")
        params.update({k.arg: bound(k.value) for k in call.keywords})
        inner = [_Scope(function.body, params), scopes[-1]]
        if any(isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)) for n in ast.walk(function)
               if n is not function):
            raise _Computed(f"{function.name}() defines functions of its own")
        opens = [n for n in ast.walk(function) if isinstance(n, ast.Call) and (
            dotted(n.func) in OPENERS or (isinstance(n.func, ast.Attribute) and n.func.attr in ("open", "read_text")))]
        if not opens:
            body = [s for s in function.body if not (isinstance(s, ast.Expr) and isinstance(s.value, ast.Constant))]
            if len(body) == 1 and isinstance(body[0], ast.Return) and body[0].value is not None:
                return "items", self.requirements(body[0].value, inner, depth + 1)
            raise _Computed(f"{function.name}() computes its value")
        if len(opens) > 1:
            raise _Computed(f"{function.name}() opens more than one file")
        node = opens[0]
        if dotted(node.func) in OPENERS:
            target = node.args[0] if node.args else next((k.value for k in node.keywords if k.arg == "file"), None)
        else:
            target = node.func.value
        if target is None:
            raise _Computed(f"{function.name}() opens a file the reader cannot name")
        return "file", self.checked(self.path(target, inner, depth + 1))

    def checked(self, path):
        found = inside(self.root, path)
        if found is None:
            raise _Computed(f"reads {path!r}, which is not a file inside the project")
        return found

    def path(self, node, scopes, depth=0):
        """The project-relative path a path expression names (`os.path.join(here, "requirements.txt")`,
        `Path(__file__).parent / "req.txt"`); raises _Computed for one that is not constant."""
        if depth > 30:
            raise _Computed("a path nested too deeply")
        if isinstance(node, ast.Constant) and isinstance(node.value, str):
            return node.value
        if isinstance(node, ast.JoinedStr) and all(isinstance(v, ast.Constant) for v in node.values):
            return "".join(str(v.value) for v in node.values)
        if isinstance(node, ast.Name):
            if node.id == "__file__":
                return "setup.py"
            return self.path(self.lookup(node.id, scopes), scopes, depth + 1)
        if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Div):
            return posixpath.join(self.path(node.left, scopes, depth + 1), self.path(node.right, scopes, depth + 1))
        if isinstance(node, ast.Attribute) and node.attr == "parent":
            return _parent(self.path(node.value, scopes, depth + 1))
        if isinstance(node, ast.Call):
            name = dotted(node.func) or ""
            last = name.rpartition(".")[2]
            if isinstance(node.func, ast.Attribute) and node.func.attr in ("resolve", "absolute", "expanduser") and not node.args:
                return self.path(node.func.value, scopes, depth + 1)
            if isinstance(node.func, ast.Attribute) and node.func.attr == "joinpath":
                parts = [self.path(node.func.value, scopes, depth + 1)] + self.parts(node.args, scopes, depth)
                return posixpath.join(*parts)
            if name in ("os.getcwd", "Path.cwd", "pathlib.Path.cwd"):
                return ""
            if last in ("join",) and name in ("os.path.join", "path.join", "join", "posixpath.join"):
                parts = self.parts(node.args, scopes, depth)
                return posixpath.join(*parts) if parts else ""
            if last in ("Path", "PurePath", "PosixPath") and name in ("Path", "PurePath", "PosixPath", "pathlib.Path",
                                                                     "pathlib.PurePath", "pathlib.PosixPath"):
                parts = self.parts(node.args, scopes, depth)
                return posixpath.join(*parts) if parts else ""
            if name in ("os.path.dirname", "path.dirname", "dirname") and len(node.args) == 1:
                return _parent(self.path(node.args[0], scopes, depth + 1))
            if name in ("os.path.abspath", "os.path.realpath", "os.path.normpath", "abspath", "realpath", "normpath",
                        "str", "os.fspath") and len(node.args) == 1:
                return self.path(node.args[0], scopes, depth + 1)
        raise _Computed(f"a file path that is not constant ({_show(node)})")

    def parts(self, args, scopes, depth):
        out = []
        for argument in args:
            if isinstance(argument, ast.Starred):
                value = argument.value
                if isinstance(value, ast.Name):
                    value = self.lookup(value.id, scopes)
                if not isinstance(value, (ast.List, ast.Tuple)):
                    raise _Computed("a file path built from unpacked values")
                out += [self.path(v, scopes, depth + 1) for v in value.elts]
            else:
                out.append(self.path(argument, scopes, depth + 1))
        return out


def _parent(path):
    """The directory of a project-relative path, where "" is the project root and ".." the folder above it."""
    path = posixpath.normpath(path) if path not in ("", ".") else ""
    if path in ("", "."):
        return ".."
    if path == ".." or path.endswith("/.."):
        return path + "/.."
    return posixpath.dirname(path)


def _setup_calls(tree):
    """(call, enclosing function or None) for each call of setup() (setup, setuptools.setup, skbuild.setup, ...)."""
    out = []

    def visit(node, function):
        for child in ast.iter_child_nodes(node):
            inner = child if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef)) else function
            if isinstance(child, ast.Call):
                name = child.func.id if isinstance(child.func, ast.Name) else \
                    child.func.attr if isinstance(child.func, ast.Attribute) else None
                if name == "setup":
                    out.append((child, function))
            visit(child, inner)
    visit(tree, None)
    return out


def read_setup_py(root):
    """{"found": whether setup() gets install_requires, "items", "left_out", "complete"} from setup.py, read with ast
    and never run.  A file the reader cannot follow (nested too deeply for it, say) counts as computed."""
    try:
        return _read_setup_py(root)
    except Exception as error:   # RecursionError, MemoryError, or a shape the reader did not expect
        return {"found": False, "items": [], "left_out": [f"setup.py could not be read ({type(error).__name__})"],
                "complete": False}


def _read_setup_py(root):
    out = {"found": False, "items": [], "left_out": [], "complete": True}
    try:
        with open(os.path.join(root, "setup.py"), encoding="utf-8-sig", errors="replace") as handle:
            source = handle.read(MAX_SOURCE + 1)
        if len(source) > MAX_SOURCE:
            raise ValueError("too large")
        tree = ast.parse(source)
    except (OSError, SyntaxError, ValueError, RecursionError, MemoryError):
        out.update(complete=False, left_out=["setup.py could not be parsed"])
        return out
    reader = _SetupPy(root, tree)
    calls = _setup_calls(tree)
    if not calls:
        out.update(complete=False, left_out=["setup.py calls no setup() that the reader can see"])
        return out
    values, notes = [], []
    for call, function in calls:
        scopes = ([_Scope(function.body)] if function is not None else []) + [reader.module]
        keywords = {k.arg: k.value for k in call.keywords if k.arg}
        for unpacked in (k.value for k in call.keywords if k.arg is None):
            try:
                mapping = _mapping(reader, unpacked, scopes)
            except _Computed as error:
                notes.append(f"setup(**{_show(unpacked)}): {error}")
                out["complete"] = False
                continue
            for key, value in mapping.items():
                keywords.setdefault(key, value)
        if "extras_require" in keywords:
            notes.append("extras_require (extras are not installed)")
        if "dependency_links" in keywords:
            notes.append("dependency_links (links are not followed)")
        if "install_requires" in keywords:
            values.append((keywords["install_requires"], scopes))
    for node, scopes in values:
        out["found"] = True
        try:
            items, why = reader.requirements(node, scopes)
        except _Computed as error:
            notes.append(f"install_requires={_show(node)}: {error}")
            out["complete"] = False
            continue
        notes += [f"install_requires item {w}" for w in why]
        if why:
            out["complete"] = False
        if out["items"] and items != out["items"]:
            notes.append("setup() is called more than once with different install_requires; the first is kept")
            out["complete"] = False
            continue
        out["items"] = items
    out["left_out"] = list(dict.fromkeys(notes))
    return out


def _mapping(reader, node, scopes, depth=0):
    """{keyword: value node} for setup(**node): a dict literal, dict(...) or a name bound to one."""
    if depth > 10:
        raise _Computed("nested too deeply")
    if isinstance(node, ast.Name):
        return _mapping(reader, reader.lookup(node.id, scopes), scopes, depth + 1)
    if isinstance(node, ast.Dict):
        out = {}
        for key, value in zip(node.keys, node.values):
            if key is None or not (isinstance(key, ast.Constant) and isinstance(key.value, str)):
                raise _Computed("a dict with keys that are not string literals")
            out[key.value] = value
        return out
    if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == "dict" and not node.args \
            and all(k.arg for k in node.keywords):
        return {k.arg: k.value for k in node.keywords}
    raise _Computed("keyword arguments the reader does not follow")


# --- what the code imports and nobody declared -----------------------------------------------------------------

class _Copy(Tree):
    """A copy of the project's files on disk: every file under `root` (.git left out)."""

    def __init__(self, root):
        self.root = root
        self.all = set()
        for directory, dirs, names in os.walk(root):
            dirs[:] = [d for d in dirs if d != ".git"]
            relative = os.path.relpath(directory, root).replace(os.sep, "/")
            for name in names:
                self.all.add(name if relative == "." else f"{relative}/{name}")
        self.py = {path for path in self.all if path.endswith(".py")}

    def files(self):
        return self.py

    def read(self, path):
        found = inside(self.root, path)   # a regular file inside the copy, through links too; never a device
        if found is None:
            return None
        try:
            full = os.path.join(self.root, found)
            if os.path.getsize(full) > MAX_SOURCE:
                return None
            with open(full, encoding="utf-8-sig", errors="replace") as handle:   # a byte-order mark is not code
                return handle.read(MAX_SOURCE + 1)
        except OSError:
            return None


def _type_checking(test):
    return (isinstance(test, ast.Name) and test.id in TYPE_CHECKING) or \
           (isinstance(test, ast.Attribute) and test.attr in TYPE_CHECKING)


def imports(tree):
    """(module, [submodule candidates], ImportFrom node of a relative import or None) for every import in a module,
    those under `if TYPE_CHECKING:` left out; `importlib.import_module("name")` counts as an import."""
    out = []

    def visit(node):
        for child in ast.iter_child_nodes(node):
            if isinstance(child, ast.If) and _type_checking(child.test):
                for statement in child.orelse:
                    visit_one(statement)
                continue
            visit_one(child)

    def visit_one(child):
        if isinstance(child, ast.Import):
            out.extend((alias.name, [], None) for alias in child.names)
        elif isinstance(child, ast.ImportFrom):
            names = [alias.name for alias in child.names if alias.name != "*"]
            if child.level:
                out.append((child.module or "", names, child))
            elif child.module:
                out.append((child.module, [f"{child.module}.{name}" for name in names], None))
        else:
            name = dynamic_import(child)
            if name:
                out.append((name, [], None))
        visit(child)

    visit(tree)
    return out


def local_names(copy, origins):
    """Top-level names the project's own modules can be imported by: those the engine treats as the project's
    (engine.repo_top_names from each changed file: the first name under every root it searches, and outermost
    packages), and every module or package that sits directly in a folder that is not itself a package, anywhere in
    the tree, since a script's own folder is on its import path (environment folders such as venv/ left out)."""
    from .engine import repo_top_names
    names = set()
    for origin in origins:
        names |= repo_top_names(copy, origin)
    packages = {path.rpartition("/")[0] for path in copy.all if path.endswith("/__init__.py")}
    for path in copy.all:
        parts = path.split("/")
        if any(part in SKIP_DIRS for part in parts[:-1]):
            continue
        directory, name = "/".join(parts[:-1]), parts[-1]
        if name == "__init__.py":
            parent = directory.rpartition("/")[0]
            if directory and parent not in packages:
                names.add(directory.rpartition("/")[2])
            continue
        if directory in packages:
            continue
        stem = name.split(".")[0]
        if name.endswith((".py", ".pyc", ".so", ".pyd")) and stem.isidentifier():
            names.add(stem)
    return names


def distribution(module, top=None):
    """(distribution, the module path it provides) for an imported module (dotted name), or (None, None)."""
    top = top_projects() if top is None else top
    parts = module.split(".")
    for count in range(len(parts), 1, -1):
        prefix = ".".join(parts[:count])
        if prefix in DISTRIBUTIONS:
            return DISTRIBUTIONS[prefix], prefix
    space = next((n for n in sorted(NAMESPACES, key=len, reverse=True) if module == n or module.startswith(n + ".")), None)
    if space is not None:
        for count in range(len(parts), NAMESPACES[space] - 1, -1):
            # The module of an API version (google.cloud.pubsub_v1) comes from the project without it.
            unversioned = re.sub(r"_v\d+(?:p\d+)?(?:alpha|beta)?\d*$", "", parts[count - 1])
            for last in dict.fromkeys([parts[count - 1], unversioned]):
                name = canonical("-".join(parts[:count - 1] + [last]))
                if last and name in top:
                    return name, ".".join(parts[:count])
        if parts[0] in DISTRIBUTIONS:
            return DISTRIBUTIONS[parts[0]], parts[0]
        return None, None
    return DISTRIBUTIONS.get(parts[0], parts[0]), parts[0]


def present(module, folders):
    """Whether one of `folders` (a pip --target folder, site-packages) holds the module `module` (a.b.c)."""
    parts = module.split(".")
    for folder in folders:
        base = os.path.join(folder, *parts)
        if os.path.isdir(base) or os.path.isfile(base + ".py"):
            return True
        try:
            names = os.listdir(os.path.dirname(base))
        except OSError:
            continue
        if any(n.startswith(parts[-1] + ".") and n.endswith((".so", ".pyd")) for n in names):
            return True
    return False


def infer(root, paths, present_in=(), top=None, limit=MAX_FILES):
    """What to install for imports nobody declared, from the files of the copy at `root` (see the module docstring).
    `paths`: the changed Python files; `present_in`: folders whose modules count as installed.  Returns a record
    whose "requirements" are the distributions to install, those imported nearest the changed files first, and
    whose "direct" are those of them that the changed files import themselves."""
    top = top_projects() if top is None else top
    record = {"files": 0, "requirements": [], "direct": []}
    copy = _Copy(root)
    origins = [path for path in dict.fromkeys(paths) if path in copy.py]
    if not origins:
        return record
    resolver = Resolver(copy, origins[0])
    queue = deque((path, 0) for path in origins)
    queued = set(origins)
    imported = {}

    def find(name, roots):
        resolver.roots = roots
        return resolver.find(name)

    while queue and record["files"] < limit:
        path, depth = queue.popleft()
        record["files"] += 1
        try:
            found = imports(ast.parse(copy.read(path) or ""))
        except (SyntaxError, ValueError, RecursionError, MemoryError):
            continue
        base, module = resolver.place(path)
        roots = [r for r in dict.fromkeys([base, "", "src", "lib", "python"]) if r == "" or r in resolver.dirs]
        is_package = path.endswith("__init__.py")
        follow = []
        for name, also, relative in found:
            if relative is not None:
                absolute = absolute_module(module, is_package, relative)
                if absolute:
                    follow += [find(n, roots) for n in [absolute, *(f"{absolute}.{a}" for a in also)]]
                continue
            top_name = name.split(".")[0]
            if top_name in STDLIB:
                continue
            hits = [find(n, roots) for n in [name, *also]]
            if any(hits) or find(top_name, roots):
                follow += hits
                continue
            for candidate in [name, *also]:
                imported.setdefault(candidate, depth)
        for hit in follow:
            if hit and hit[0].endswith(".py") and hit[0] not in queued:
                queued.add(hit[0])
                queue.append((hit[0], depth + 1))
    local = local_names(copy, origins)
    kept, mapped, unmapped = {}, set(), set()
    notes = {"local": set(), "private": set(), "usually_local": set(), "already_installed": set(),
             "not_in_top_list": set()}
    for name, depth in sorted(imported.items(), key=lambda item: (item[1], item[0])):
        first = name.split(".")[0]
        if first in local:
            notes["local"].add(first)
            continue
        if first.startswith("_"):
            notes["private"].add(first)
            continue
        if first in USUALLY_LOCAL:
            notes["usually_local"].add(first)
            continue
        project, provides = distribution(name, top)
        if project is None:
            unmapped.add(name)
            continue
        mapped.add(name)
        if present(provides, present_in):
            notes["already_installed"].add(provides)
        elif canonical(project) not in top:
            notes["not_in_top_list"].add(f"{provides} ({project})" if canonical(project) != canonical(provides) else provides)
        else:
            kept.setdefault(canonical(project), (depth, provides))
    # A namespace (`google`, `azure`) names no project of its own; it is worth a note only when nothing under it did.
    notes["no_distribution"] = {name for name in unmapped if not any(other.startswith(name + ".") for other in mapped)
                                and not any(name.startswith(other + ".") for other in unmapped)}
    ranked = sorted(kept.items(), key=lambda item: (item[1][0], item[0]))
    record["requirements"] = [project for project, _ in ranked[:MAX_INFERRED]]
    record["direct"] = [project for project, (depth, _) in ranked[:MAX_INFERRED] if depth == 0]
    record["modules"] = {provides: project for project, (_, provides) in ranked[:MAX_INFERRED]}
    if len(ranked) > MAX_INFERRED:
        record["over_the_cap"] = [project for project, _ in ranked[MAX_INFERRED:]]
    for key, values in notes.items():
        if values:
            record[key] = sorted(values)[:40]
    if queue:
        record["files_not_read"] = len(queue)
    return record


def stages(record):
    """The requirements of an `infer` record in the groups to install them in, one pip call each: those the changed
    files import themselves, then the rest.  A large distribution among the rest (one that brings a GPU toolkit,
    say) that runs out the install's time then costs only its own group."""
    wanted = record.get("requirements") or []
    direct = set(record.get("direct") or ())
    return [group for group in ([r for r in wanted if r in direct], [r for r in wanted if r not in direct]) if group]


# --- installing, wheels only ---------------------------------------------------------------------------------

NO_WHEEL = re.compile(r"Could not find a version that satisfies the requirement ([A-Za-z0-9][A-Za-z0-9._-]*)[^\n(]*"
                      r"((?:\([^)\n]*\)\s*)*)")


def resume_option():
    """pip's option to resume a download the network cut off (pip 25.1 and later; older pips have none)."""
    try:
        from importlib.metadata import version
        major, minor = (int(part) for part in version("pip").split(".")[:2])
    except Exception:
        return []
    return ["--resume-retries", str(RESUME_RETRIES)] if (major, minor) >= (25, 1) else []


def without_wheel(output, wanted):
    """The requirements in `wanted` that pip's failure names as having no wheel, directly or through a requirement
    of theirs ("(from parent)"); empty when the message names none of them."""
    names = {canonical(re.match(r"[A-Za-z0-9][A-Za-z0-9._-]*", r.strip()).group(0)): r for r in wanted}
    found = []
    for match in NO_WHEEL.finditer(output):
        name = canonical(match.group(1))
        parents = [p.strip() for p in re.findall(r"\(from ([^)\n]*)\)", match.group(2)) if not p.startswith("versions:")]
        for candidate in [name, *(canonical(re.match(r"[A-Za-z0-9][A-Za-z0-9._-]*", p).group(0)) for p in parents
                                  if re.match(r"[A-Za-z0-9]", p))]:
            if candidate in names and names[candidate] not in found:
                found.append(names[candidate])
                break
    return found


def install_wheels(pip, wanted, fresh=None, rounds=RETRY_ROUNDS):
    """Install `wanted` with `pip(requirements)` (it returns a CompletedProcess; wheels only, into one folder).

    One requirement without a wheel fails the whole install.  pip names the first such requirement it meets (or
    the requirement that needs it); that one is left out and the rest are installed together again, into the same
    folder, so shared dependencies are installed once.  Only when pip's message names none of them (a version
    conflict, say) are they installed one after another, still into that one folder, where a package already there
    is kept.  `fresh()`, when given, empties the folder before each retry.  Returns (["requirement: why" for each
    one not installed], a record: "joint_install" (why the first try failed), "one_at_a_time").  A timeout
    (subprocess.TimeoutExpired) is the caller's to handle."""
    record, failed = {}, []
    wanted = list(wanted)

    def output(done):
        return (done.stdout or "") + (done.stderr or "")

    done = pip(wanted)
    if done.returncode != 0:
        record["joint_install"] = failure_line(output(done))
    count = 0
    while done.returncode != 0 and wanted and count < rounds:
        count += 1
        left_out = without_wheel(output(done), wanted)
        if not left_out:
            break
        failed += [f"{r}: " + failure_line(output(done))[:150] for r in left_out]
        wanted = [r for r in wanted if r not in left_out]
        if fresh:
            fresh()
        if wanted:
            done = pip(wanted)
    if wanted and done.returncode != 0:
        record["one_at_a_time"] = True
        if fresh:
            fresh()
        for requirement in wanted:
            one = pip([requirement])
            if one.returncode != 0:
                failed.append(f"{requirement}: " + failure_line(output(one))[:150])
    return failed, record


VERSION = re.compile(r"^(\d+!)?\d+(\.\d+)*((a|b|rc)\d+)?(\.post\d+)?(\.dev\d+)?(\+[a-z0-9]+(\.[a-z0-9]+)*)?$", re.I)


def versions(folders):
    """{normalized name: version} of the distributions in `folders` (site-packages, pip --target folders), read
    from their .dist-info folder names, the first folder that has a name winning, as on an import path.  A name
    with two versions in one folder (pip --target keeps a package already there and adds the new one's metadata)
    and a version that is not in PEP 440's form are left out: these are constraints for pip, which refuses
    malformed ones."""
    out = {}
    for folder in folders:
        seen = {}
        try:
            entries = os.listdir(folder)
        except OSError:
            continue
        for entry in entries:
            name, _, version = entry[:-len(".dist-info")].rpartition("-") if entry.endswith(".dist-info") else ("", "", "")
            if name and re.match(r"^[A-Za-z0-9][A-Za-z0-9._]*$", name) and VERSION.match(version):
                seen.setdefault(canonical(name), set()).add(version)
        for name, found in seen.items():
            if len(found) == 1:
                out.setdefault(name, next(iter(found)))
    return out
