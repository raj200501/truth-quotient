"""What a project's code needs installed, found without running any of its code.

The GitHub Action (action.py) and the agent-PR study's runner (research/studies/claim_check/run_aidev.py)
use this to choose what to install before a check, so that code which uses packages runs for real
(inside the sandbox) instead of against stand-ins.

What a project declares, for the runner's install (`declared`; the Action hands requirements files and pyproject.toml
to pip itself, and runs the build with `pip install .` where only setup.py, setup.cfg or a build backend declares
them): a requirements file (REQUIREMENTS); else the dependencies listed in pyproject.toml (or the requirements files
that `[tool.setuptools.dynamic]` names for them); else the `install_requires` that setup.py passes to setuptools'
or distutils' setup(), read with `ast` and never run: a literal list or tuple of strings, a name bound to one that
nothing anywhere in the file may change (no append(), +=, item assignment or call that could, through any name that
may hold the same list or a dict that holds it), or the lines of a requirements file that it reads line by line from
a constant path inside the project (`open("requirements.txt").read().splitlines()`, a `Path` read, a comprehension
or filter that only strips lines and drops blank and comment lines, a function of setup.py's that returns such a
read; never a file it parses as JSON, INI, YAML or TOML); else `[options] install_requires` in setup.cfg, split and
cleared of comments as setuptools does.  Everything else there (extras, dependency_links, values computed in other
ways) is left out, and the result says what was left out and why.  Checking that each requirement is one pip accepts
is the caller's (`invalid`).

What a guess may never touch (`declared_names`): every project that the repository names as a dependency anywhere,
whatever its version or marker and whether or not it could be installed, because a guess would bring it in at
another version than the one the project pins.  Two readers find them, in every folder of the copy outside
environment folders (ENVIRONMENT_DIRS).  The structured reader takes requirements and constraints files (by name,
and every file that one of the files below names), pyproject.toml (the project's dependencies and extras,
dependency groups, the build system's requirements, the tables of Poetry, PDM, uv, Flit and Hatch), setup.py and
setup.cfg (install_requires, extras_require, tests_require, setup_requires; a setup.py that is no packaging script
is ignored), Pipfile, Pipfile.lock, poetry.lock, pdm.lock, uv.lock, tox.ini and conda environment files.  The text
scan (`scan`) reads every other text file as well (not those with a binary ending or a NUL byte near their start),
up to MAX_SCAN_BYTES each, MAX_SCAN_FILES in all and SCAN_SECONDS, and takes every requirement-shaped token with a
version operator (`name==1`, `name>=1`, `name~=1`, `name<2`, `name!=1`, `name===1`, inside quotes, after
`pip install` or anywhere else), every direct reference (`name @ https://...`), every link's `#egg=name`, every
wheel's file name, every TOML entry that gives a project a version (`name = "==1.0"`, `name = {version = "^1"}`),
every YAML list item with a version (`- name=1.0`, `- name 1.0`), every `name=1.0` line of a .txt file (conda's
spec files) and every `conda install` argument with a version.  When a declaration cannot be read in full, or the
scan could not read every text file, nothing is guessed (`guess`); nor when the guess takes longer than
GUESS_SECONDS.

What its code imports and nobody declared (`infer`): the modules that the changed Python files import, and
transitively the project's own modules that they import (at most MAX_FILES files, as they are at the base commit;
a file too deep for the parser is skipped), less the standard library, optional imports (the code runs without them
by design: imports in a `try:` whose handlers catch ImportError, in such a handler, under `suppress(ImportError)`,
under an `if` that probes for a module or tests a name assigned from such a probe, and every module whose name a
probe call anywhere in the repository's Python code gives as a string: find_spec, import_module, find_loader,
get_loader, importlib.metadata's version, distribution and metadata, __import__, or a function whose name says
"available"), every name that a folder or module file of the project has anywhere in the tree (`local_names`), names
that are usually a project's own module (USUALLY_LOCAL), and modules already installed.  Each module left is mapped
to the distribution that provides it (DISTRIBUTIONS for names that differ from their distribution, NAMESPACES for
packages such as azure.* and google.cloud.*, else the same name, unless NOT_THE_MODULE says that the project of that
name is another library) and kept only when that distribution is among the most-downloaded projects on PyPI
(data/top_pypi_projects.txt): a name outside that list could be anybody's package.

What the projects a declared install could not install would have brought in (`declared_dependencies`): their own
requirements, read from the package index's metadata two levels deep, for the runner to count as declared.

Installing is up to the callers: from wheels only (`install_wheels` leaves out what has none), so that
no package's code runs while it is installed, into a folder that only the sandbox imports, in two groups
(`stages`): what the changed files import themselves, then the rest.  Both callers give pip PyTorch's index of
builds for the CPU alone as an extra index (`TorchIndex`) for an install that names torch, torchvision or
torchaudio, when no index was configured and the index answers, so that torch comes without CUDA.
"""
import ast
import configparser
import contextvars
import functools
import importlib
import json
import os
import posixpath
import re
import sys
import time
from collections import deque

from .slicer import STDLIB, Resolver, Tree, absolute_module, dynamic_import

REQUIREMENTS = ("requirements.txt", "requirements/base.txt", "requirements/main.txt", "requirements/prod.txt")
TOP_PROJECTS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "top_pypi_projects.txt")
MAX_FILES = 300              # files whose imports are read: the changed ones, then the project's modules they import
MAX_INFERRED = 50            # distributions installed for imports nobody declared, those imported nearest first
MAX_SOURCE = 2_000_000       # bytes: a larger file is not read
MAX_DECLARATIONS = 500       # files read for the projects a repository declares: past that, nothing is guessed
MAX_LOCK = 30_000_000        # bytes: a larger lock file is not read (and nothing is guessed)
GUESS_SECONDS = 60           # a guess that takes longer is given up, and nothing is guessed
MAX_SCAN_FILES = 5_000       # text files the scan reads for pinned requirements and probes: past that, nothing is guessed
MAX_SCAN_BYTES = 1_000_000   # bytes: a larger file is not scanned
SCAN_SECONDS = 30            # the scan's own time limit, within GUESS_SECONDS: past it, nothing is guessed
METADATA_FETCHES = 40        # fetches of package metadata for what declared projects that did not install require
RETRY_ROUNDS = 25            # joint installs retried without a requirement pip named as having no wheel
RESUME_RETRIES = 5           # a large download cut off by the network resumes instead of failing the install
# Test files.  A guess reads the imports of a pull request's other modified Python files (modified_code): the
# files the runner checks, and the same for the Action.
TEST_PATH = re.compile(r"(?:^|/)(?:tests?|testing)/|(?:^|/)test_[^/]*\.py$|_test\.py$|(?:^|/)conftest\.py$")
# Folders that hold an environment or other projects' installed files, not the project's own: left out of the copy's
# files (_Copy), as is any folder that holds a pyvenv.cfg (a virtual environment under another name).
ENVIRONMENT_DIRS = frozenset({".git", ".hg", ".svn", ".tox", ".nox", ".venv", "venv", "virtualenv", ".virtualenv",
                              "site-packages", "dist-packages", "node_modules", "__pycache__", ".eggs"})
# Endings of files that are, or build, an importable module: sources, stubs, Cython, compiled modules, and the C, C++
# and Fortran sources of extension modules.
MODULE_SUFFIXES = (".py", ".pyw", ".pyi", ".pyx", ".pxd", ".pxi", ".pyc", ".so", ".pyd", ".c", ".cc", ".cpp", ".cxx",
                   ".f", ".f90", ".pyf")

# Modules whose distribution has another name.  The first group is the usual list; each one after it was
# added because the project that has the module's own name on PyPI is missing, a placeholder, or another
# library (PyPI's `jwt`, `bson`, `whisper`, `umap` and `imblearn` are not the libraries those imports mean);
# the last group names the projects that provide parts of vendor packages.
DISTRIBUTIONS = {
    "PIL": "pillow", "yaml": "pyyaml", "sklearn": "scikit-learn", "cv2": "opencv-python-headless",
    "bs4": "beautifulsoup4", "dateutil": "python-dateutil", "Crypto": "pycryptodome", "jwt": "pyjwt",
    "dotenv": "python-dotenv", "google.protobuf": "protobuf", "attr": "attrs", "OpenSSL": "pyopenssl",
    "git": "gitpython", "zmq": "pyzmq", "skimage": "scikit-image", "fitz": "pymupdf", "magic": "python-magic",
    "serial": "pyserial", "docx": "python-docx", "pptx": "python-pptx",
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
    "debug_toolbar": "django-debug-toolbar", "decouple": "python-decouple",
    "crispy_forms": "django-crispy-forms", "storages": "django-storages", "opensearchpy": "opensearch-py",
    "osgeo": "gdal", "cairo": "pycairo", "pyximport": "cython", "pdfminer": "pdfminer.six",
    "speech_recognition": "speechrecognition", "telebot": "pytelegrambotapi", "discord": "discord.py",
    "gi": "pygobject", "ffmpeg": "ffmpeg-python", "whisper": "openai-whisper", "hydra": "hydra-core",
    "absl": "absl-py", "nmap": "python-nmap", "readability": "readability-lxml",
    "newspaper": "newspaper3k", "ldap": "python-ldap", "snappy": "python-snappy", "jenkins": "python-jenkins",
    "opentelemetry": "opentelemetry-api", "mysql.connector": "mysql-connector-python", "argon2": "argon2-cffi",
    "community": "python-louvain", "slack": "slackclient", "weaviate": "weaviate-client",
    "tortoise": "tortoise-orm", "strawberry": "strawberry-graphql", "can": "python-can", "factory": "factory-boy",
    "vcr": "vcrpy", "llama_cpp": "llama-cpp-python", "past": "future", "imblearn": "imbalanced-learn",
    "MeCab": "mecab-python3",

    "snowflake.connector": "snowflake-connector-python", "snowflake.snowpark": "snowflake-snowpark-python",
    "snowflake.core": "snowflake-core", "databricks.sdk": "databricks-sdk", "databricks.sql": "databricks-sql-connector",
    "databricks.connect": "databricks-connect",
}
# Namespace packages, split among distributions named after the module path (azure.storage.blob comes from
# azure-storage-blob): the longest such name on the list wins, with at least this many parts, so that the bare
# namespace (the deprecated `azure` meta-package, the `azure-storage` and `azure-mgmt` bundles) is never installed.
NAMESPACES = {"azure": 2, "azure.mgmt": 3, "azure.storage": 3, "azure.keyvault": 3, "google": 2, "google.cloud": 3,
              "opentelemetry": 2, "zope": 2, "jaraco": 2, "backports": 2, "sphinxcontrib": 2, "ruamel": 2, "oslo": 2,
              "snowflake": 2, "databricks": 2}
# Modules whose same-name project on PyPI is not the module, or only one of several projects that provide it, so
# that the name alone does not say what to install: never installed on a guess.  PyPI's `acme` is the ACME
# protocol client, and dm-acme provides an `acme` too; `snowflake` is a namespace meta-package and `databricks` a
# command-line tool; `ConfigParser` is Python 2's own module (the `configparser` project is a backport of
# Python 3's); `dbt` does not bring dbt-core; `delta` parses durations (Delta Lake's module comes from delta-spark);
# `environ`, `gnupg`, `mecab`, `multipart`, `opencc` and `whois` are each provided by two unrelated projects, and
# `fpdf` by the old PyFPDF and by its fork fpdf2, whose API differs.
NOT_THE_MODULE = frozenset({"acme", "configparser", "databricks", "dbt", "delta", "environ", "fpdf", "gnupg", "mecab",
                            "multipart", "opencc", "snowflake", "whois"})
# Other projects that provide the module a guess maps to a project: when the repository declares one of them, the
# module gets no guess (opencv-python declared, so cv2 does not bring opencv-python-headless).
ALTERNATIVES = {
    "cv2": {"opencv-python", "opencv-contrib-python", "opencv-python-headless", "opencv-contrib-python-headless"},
    "PIL": {"pillow", "pillow-simd", "pil"}, "Crypto": {"pycryptodome", "pycrypto"}, "fpdf": {"fpdf", "fpdf2"},
    "magic": {"python-magic", "python-magic-bin"}, "discord": {"discord-py", "py-cord"},
    "psycopg2": {"psycopg2", "psycopg2-binary"}, "faiss": {"faiss-cpu", "faiss-gpu"}, "kafka": {"kafka-python-ng"},
    "yaml": {"pyyaml"}, "jwt": {"pyjwt"}, "community": {"python-louvain"},
}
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
# Exceptions whose handler makes the imports of its `try:` optional: the code runs on without them.
IMPORT_ERRORS = {"ImportError", "ModuleNotFoundError", "Exception", "BaseException"}
# Calls that ask whether a module can be imported or is installed (and any call whose name holds "available", such
# as is_torch_available): imports under an `if` that asks, or that tests a name assigned from such a call, are
# optional, and so is every module whose name such a call gives as a string, anywhere in the repository.
PROBES = {"find_spec", "find_loader", "get_loader", "module_available", "import_module", "__import__", "version",
          "distribution", "metadata", "get_distribution"}
_PROBE_NAMES = r"(?:find_spec|find_loader|get_loader|import_module|__import__|version|distribution|metadata|" \
               r"get_distribution|\w{0,80}[Aa]vailable\w{0,80})"
PROBE_CALL = re.compile(r"\b" + _PROBE_NAMES + r"[ \t]*\(\s*(?:[A-Za-z_]\w{0,40}\s*=\s*)?[rRuU]?(['\"])"
                        r"([A-Za-z_][\w.-]{0,200})\1")
PROBE_ASSIGNMENT = re.compile(r"^[ \t]*(?:(?:self|cls)\.)?([A-Za-z_]\w{0,100})[ \t]*(?::[^=\n]{0,200})?=(?!=)"
                              r"[^\n]{0,500}?\b" + _PROBE_NAMES + r"[ \t]*\(", re.M)
NAME = re.compile(r"[A-Za-z0-9](?:[A-Za-z0-9._-]*[A-Za-z0-9])?")
LOCKED_NAME = re.compile(r"""\bname\s*=\s*["']([A-Za-z0-9][A-Za-z0-9._-]*)["']""")
# The text scan (`scan`): a requirement with a version operator anywhere (`name==1`, `"name>=1.2"`, `name[x]~=1`),
# a TOML entry that gives a project a version (`name = "==1.0"`, `name = "1.0.*"`, `name = {version = "^1"}`), a YAML
# list item with one (`- name=1.0`, `- name 1.0`, conda's forms) and a `conda install` argument with one.
_PROJECT = r"([A-Za-z0-9](?:[A-Za-z0-9._-]{0,200}[A-Za-z0-9])?)"
_EXTRAS = r"(?:\[[^\]\n]{0,200}\])?"
PIN = re.compile(r"(?<![\w.+/@:-])" + _PROJECT + _EXTRAS + r"[ \t]*\(?[ \t]*(?:===|==|!=|~=|<=|>=|<|>)[ \t]*['\"]?[ \t]*v?\d")
# A direct reference (`name @ https://...`, `name @ git+https://...`, `name @ file:...`), a link's #egg=name, and a
# wheel's file name (name-1.0-py3-none-any.whl): each fixes what gets installed as much as a version does.
DIRECT = re.compile(r"(?<![\w.+/@:-])" + _PROJECT + _EXTRAS + r"[ \t]*@[ \t]*(?:[a-z]+\+)?(?:https?|file|ssh|git)[:/]")
EGG = re.compile(r"[#&]egg=" + _PROJECT)
WHEEL_FILE = re.compile(r"(?<![\w.+-])([A-Za-z0-9](?:[A-Za-z0-9_.]{0,200}[A-Za-z0-9])?)-\d[\w.!+]{0,60}"
                        r"(?:-\d[\w.]{0,20})?-[\w.]{1,40}-[\w.]{1,40}-[\w.]{1,80}\.whl\b")
# A conda spec file's line (`name=1.0`, `name=1.0=build`): .txt files only.
CONDA_LINE = re.compile(r"^[ \t]*" + _PROJECT + r"[ \t]*=[ \t]*\d", re.M)
PIN_TABLE = re.compile(r"^[ \t]*[\"']?" + _PROJECT + r"[\"']?[ \t]*=[ \t]*(?:\{[^}\n]{0,200}?\bversion[ \t]*=[ \t]*)?"
                       r"[\"'][ \t]*(?:===|==|!=|~=|<=|>=|<|>|\^|~)?[ \t]*\d", re.M)
PIN_ITEM = re.compile(r"^[ \t]*-[ \t]+[\"']?" + _PROJECT + _EXTRAS + r"(?:[ \t]*(?:===|==|=|!=|~=|<=|>=|<|>)|[ \t]+)"
                      r"[ \t]*\d", re.M)
CONDA_INSTALL = re.compile(r"\b(?:conda|mamba|micromamba)[ \t]+install\b[^\n]*")
CONDA_PIN = re.compile(r"(?<![\w.-])" + _PROJECT + r"=+\d")
# What each line-bound pattern above cannot match without, found first (`_lines_with`): matching such a pattern at
# every position of a large text is slow, and a line holds a match only where it holds this.
PIN_HINT = re.compile(r"(?:===|==|!=|~=|<=|>=|<|>)[ \t]*['\"]?[ \t]*v?\d")
DIRECT_HINT = re.compile(r"@[ \t]*(?:[a-z]+\+)?(?:https?|file|ssh|git)[:/]")
WHEEL_HINT = re.compile(r"\.whl\b")
CONDA_HINT = re.compile(r"(?:conda|mamba)[ \t]+install\b")
PROBE_HINT = re.compile(r"find_spec|find_loader|get_loader|import_module|__import__|version|distribution|metadata|"
                        r"[Aa]vailable")
# Files the scan does not open: what these endings hold is not text.
BINARY_SUFFIXES = (".png", ".jpg", ".jpeg", ".gif", ".bmp", ".ico", ".icns", ".webp", ".tif", ".tiff", ".psd", ".pdf",
                   ".zip", ".gz", ".tgz", ".bz2", ".xz", ".zst", ".7z", ".rar", ".tar", ".whl", ".egg", ".jar", ".war",
                   ".so", ".pyd", ".dll", ".dylib", ".exe", ".bin", ".o", ".a", ".lib", ".obj", ".class", ".pyc",
                   ".pyo", ".pkl", ".pickle", ".npy", ".npz", ".h5", ".hdf5", ".parquet", ".feather", ".arrow",
                   ".onnx", ".pt", ".ckpt", ".safetensors", ".tflite", ".mp3", ".mp4", ".wav", ".flac", ".ogg",
                   ".avi", ".mov", ".mkv", ".webm", ".ttf", ".otf", ".woff", ".woff2", ".eot", ".db", ".sqlite",
                   ".sqlite3", ".xlsx", ".xls", ".docx", ".doc", ".pptx", ".ppt", ".odt", ".ods")


def canonical(name):
    """A project name normalized as in PEP 503 (`Typing_Extensions` -> `typing-extensions`)."""
    return re.sub(r"[-_.]+", "-", name).lower()


@functools.lru_cache(maxsize=4)
def top_projects(path=TOP_PROJECTS):
    """The most-downloaded PyPI projects (normalized names) from the vendored list."""
    with open(path, encoding="utf-8") as handle:
        return frozenset(canonical(line.strip()) for line in handle if line.strip() and not line.startswith("#"))


_DEADLINE = contextvars.ContextVar("claimcheck_guess_deadline", default=None)


class TimeUp(BaseException):
    """A guess ran past its time limit (GUESS_SECONDS, set by `guess`): a BaseException, so that no reader's own
    `except Exception` takes it for a file it could not read."""


def _tick():
    """Raise TimeUp once the running guess is past its time limit; the loops that read the copy call this."""
    deadline = _DEADLINE.get()
    if deadline is not None and time.monotonic() > deadline:
        raise TimeUp()


def _decode(data):
    """The text of a file's bytes as pip and setuptools would read it: a UTF-16 or UTF-8 byte-order mark honored,
    else UTF-8, undecodable bytes replaced."""
    if data.startswith((b"\xff\xfe", b"\xfe\xff")):
        return data.decode("utf-16", "replace")
    return data.decode("utf-8-sig", "replace")


def skip(record, reason):
    """A guess record (`infer`, `guess`) turned into one that installs nothing: "status" "skipped", the reason, and
    in "not_guessed" what it would have installed.  A record with nothing to install is left as it is."""
    if record.get("requirements"):
        record.update(status="skipped", not_guessed=record["requirements"], requirements=[], direct=[], modules={},
                      reason=reason)
        record.pop("over_the_cap", None)
    return record


def scrub(text):
    """Text for a report with the credentials in any URL (https://user:token@host) hidden, as pip hides them."""
    return re.sub(r"(?<=://)[^/\s@]+@", "****@", text)


def failure_line(output):
    """The line of a failed install's output that says why: the last pip error, else the last line that
    is not one of pip's notices."""
    lines = [line.strip() for line in output.splitlines() if line.strip() and not line.strip().startswith("[notice]")]
    errors = [line for line in lines if line.startswith("ERROR:")]
    return scrub((errors or lines or [""])[-1])[:200]


def modified_code(changed):
    """The files whose imports a guess reads, for the runner and the Action alike: the modified Python files of a
    pull request (`changed`: (status, path) pairs from `git diff --name-status --no-renames`, status M), test files
    (TEST_PATH) left out."""
    return sorted({path for status, path in changed
                   if status == "M" and path.endswith(".py") and not TEST_PATH.search(path)})


# --- requirement strings -------------------------------------------------------------------------------------------

@functools.lru_cache(maxsize=1)
def requirement_class():
    """packaging's (Requirement, InvalidRequirement): the copy inside pip, which is what pip itself applies, else the
    packaging project; (None, None) when neither can be imported."""
    for module in ("pip._vendor.packaging.requirements", "packaging.requirements"):
        try:
            loaded = importlib.import_module(module)
            return loaded.Requirement, loaded.InvalidRequirement
        except Exception:   # not installed, or a copy that does not import
            continue
    return None, None


def invalid(requirement):
    """Why pip would refuse the requirement string `requirement`, or None when packaging's Requirement accepts it."""
    requirement_type, invalid_type = requirement_class()
    if requirement_type is None:
        return "no requirement parser could be imported to check it"
    try:
        requirement_type(requirement)
    except invalid_type as error:
        return "not a valid requirement (" + (str(error).splitlines() or [""])[0][:100] + ")"
    except Exception as error:   # a parser that fails in another way: refused all the same
        return f"not a valid requirement ({type(error).__name__})"
    return None


def parse_strings(strings):
    """The requirements in strings as setuptools reads them (setup.py's install_requires and extras, setup.cfg's
    lists; setuptools' _reqs.parse_strings): one per line, blank lines and lines that start with # dropped, a " #"
    comment cut off, a line that ends in a backslash joined to the next."""
    lines = (line.strip() for text in strings for line in text.splitlines())
    lines = iter([line.partition(" #")[0] for line in lines if line and not line.startswith("#")])
    out = []
    for item in lines:
        while item.endswith("\\"):
            try:
                item = item[:-2].strip() + next(lines)
            except StopIteration:
                return out
        if item.strip():
            out.append(item.strip())
    return out


def requirement_name(text):
    """The canonical name of the project a requirement string or requirements-file line names, or None when it names
    none that can be told: `name[extra]>=1; marker`, `name @ url`, a URL or path with #egg=name, the file name of a
    wheel or source archive."""
    text = text.strip()
    egg = re.search(r"[#&]egg=([A-Za-z0-9][A-Za-z0-9._-]*)", text)
    if egg:
        return canonical(re.sub(r"-\d.*$", "", egg.group(1)))
    head = text.split(";")[0].strip()
    direct = re.match(r"([A-Za-z0-9][A-Za-z0-9._-]*)\s*(?:\[[^\]]*\])?\s*@", head)
    if direct:
        return canonical(direct.group(1))
    if "://" in head or head.startswith((".", "/", "~", "\\")) or "/" in head or "\\" in head or \
            head.lower().endswith((".whl", ".zip", ".tar.gz", ".tgz", ".tar.bz2")):
        base = re.split(r"[/\\]", head.split("#")[0].split("?")[0].rstrip("/\\"))[-1]
        wheel = re.match(r"([A-Za-z0-9][A-Za-z0-9._]*)-\d[^-]*(?:-\d[^-]*)?-[^-]+-[^-]+-[^-]+\.whl$", base)
        if wheel:
            return canonical(wheel.group(1))
        archive = re.match(r"(.+?)-\d[^-]*\.(?:tar\.gz|tar\.bz2|tgz|zip)$", base)
        if archive and NAME.fullmatch(archive.group(1)):
            return canonical(archive.group(1))
        return None
    match = NAME.match(head)
    return canonical(match.group(0)) if match else None


# --- what a project declares ------------------------------------------------------------------------------------

def _toml(path):
    """The parsed TOML file at `path` (a byte-order mark allowed), or None."""
    import tomllib
    try:
        with open(path, "rb") as handle:
            data = handle.read(MAX_SOURCE + 1)
        if len(data) > MAX_SOURCE:
            return None
        return tomllib.loads(data.removeprefix(b"\xef\xbb\xbf").decode("utf-8"))
    except (OSError, ValueError, RecursionError, MemoryError):   # TOMLDecodeError and UnicodeDecodeError are ValueErrors
        return None


def pyproject(root):
    """The parsed pyproject.toml at the root, or None (also for a link that leads outside the copy)."""
    found = inside(root, "pyproject.toml")
    if found is None:
        return None
    return _toml(os.path.join(root, found))


def inside(root, path):
    """`path` (relative to the project root) if it names a file inside the project, else None."""
    if not isinstance(path, str) or not path or os.path.isabs(path) or "\0" in path:
        return None
    real_root = os.path.realpath(root)
    full = os.path.realpath(os.path.join(real_root, path))
    if not full.startswith(real_root + os.sep) or not os.path.isfile(full):
        return None
    return os.path.relpath(full, real_root).replace(os.sep, "/")


def _inside_folder(root, path):
    """Whether `path` (relative to the project root) names a folder inside the project."""
    if not isinstance(path, str) or not path or os.path.isabs(path) or "\0" in path:
        return False
    real_root = os.path.realpath(root)
    full = os.path.realpath(os.path.join(real_root, path))
    return (full == real_root or full.startswith(real_root + os.sep)) and os.path.isdir(full)


def local_path(requirement):
    """The local path that a requirement line (or the value of its -e) gives, as pip takes it: `.`, `./pkg`,
    `file:./pkg`, `.[extra]`, relative to the folder pip runs in; None for an empty one.  Whether it names a folder
    inside the copy is for _inside_folder to say."""
    text = re.sub(r"^file:(//)?", "", requirement.split("#")[0].strip().strip("'\""))
    text = re.sub(r"\[[^\]]*\]$", "", text.strip())
    return text or None


def declared(root, requirement_files=True):
    """What the project at `root` declares, in the order the runner's install takes it:
    {"source": the file that declares it (None: nothing found), "items": [("req", requirement) | ("file", path
    of a requirements file inside the project)], "left_out": [what was left out, and why], "complete": whether
    the dependencies were read in full (extras and links do not count), "build": whether the project declares a
    build (setup.py, setup.cfg or a pyproject.toml build system)}.  Nothing here runs the project's code, and
    nothing here checks that a requirement is one pip accepts (`invalid`).  With `requirement_files` false, requirements files
    (REQUIREMENTS) are passed over: what the project's own build declares, as for a folder that a requirements file
    names (`-e .`).  A setup.py that is no packaging script (read_setup_py) is passed over, and left_out says so."""
    data = pyproject(root) or {}
    build = "build-system" in data or any(os.path.isfile(os.path.join(root, n)) for n in ("setup.py", "setup.cfg"))
    ignored = []

    def result(source, items=(), left_out=(), complete=True):
        return {"source": source, "items": list(items), "left_out": ignored + list(left_out), "complete": complete,
                "build": build}

    for name in REQUIREMENTS if requirement_files else ():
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
    setup = read_setup_py(root) if os.path.lexists(os.path.join(root, "setup.py")) else None
    if setup is not None and setup.get("ignored"):
        ignored.append(setup["ignored"])
        setup = None
    if setup is not None and (setup["found"] or not setup["complete"]):
        return result("setup.py", setup["items"], setup["left_out"], setup["complete"])
    config = read_setup_cfg(root) if os.path.lexists(os.path.join(root, "setup.cfg")) else None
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


def _reading(found=False):
    """The record read_setup_py and read_setup_cfg return ("names_why": why the names are not complete)."""
    return {"found": found, "items": [], "left_out": [], "complete": True, "names": set(), "names_complete": True,
            "names_why": [], "files": set()}


def _names_unread(out, why):
    """Mark the names of a read_setup_* record incomplete, for the reason `why`."""
    out["names_complete"] = False
    if why not in out["names_why"]:
        out["names_why"].append(why)


def _count_names(out, items, where):
    """Add the projects that `items` ([("req", text) | ("file", path)]) name to a read_setup_* record: the names of
    requirements, and the files, whose own names declared_names reads."""
    for kind, value in items:
        if kind == "file":
            out["files"].add(value)
            continue
        name = requirement_name(value)
        if name is None:
            note = f"{where} item {value[:80]!r}: names no project the reader can tell"
            out["left_out"].append(note)
            _names_unread(out, note)
        else:
            out["names"].add(name)


def read_setup_cfg(root, folder=""):
    """setup.cfg (in `folder` of the copy at `root`), read as setuptools reads it: {"found": whether it has
    `[options] install_requires`, "items": its requirements and files, "left_out", "complete", "names": the
    projects named by install_requires, setup_requires, tests_require, `[options.extras_require]` and the project's
    own name, "names_complete", "files": the requirements files they name}.  A list is split into lines (at
    semicolons when it is one line); lines that start with # are dropped and " #" comments cut off; a value that
    starts with `file:` names files inside the project (setuptools reads them as lists, the runner as requirements
    files)."""
    out = _reading()
    config = configparser.ConfigParser(interpolation=None)
    config.optionxform = str            # setuptools reads option names as written
    found = inside(root, posixpath.join(folder, "setup.cfg") if folder else "setup.cfg")
    try:
        if found is None:
            raise OSError("not a regular file inside the copy")
        with open(os.path.join(root, found), "rb") as handle:
            data = handle.read(MAX_SOURCE + 1)
        if len(data) > MAX_SOURCE:
            raise ValueError("larger than the reader reads")
        config.read_string(_decode(data))
    except (configparser.Error, OSError, ValueError, RecursionError, MemoryError) as error:
        note = f"setup.cfg could not be read ({type(error).__name__}: {str(error)[:80]})"
        out["left_out"].append(note)
        out["complete"] = False
        _names_unread(out, note)
        return out

    def get(section, key):
        for option in (key, key.replace("_", "-")):
            if config.has_option(section, option):
                return config.get(section, option)
        return None

    def parsed(label, value):
        """([("req", text) | ("file", path)], whether every file named is inside the project) for one list."""
        if value.startswith("file:"):
            items, complete = [], True
            for name in (part.strip() for part in value[len("file:"):].split(",")):
                found = inside(root, posixpath.join(folder, name)) if name else None
                if found:
                    items.append(("file", found))
                else:
                    out["left_out"].append(f"setup.cfg {label} file: {name[:80]}: not a file inside the project")
                    complete = False
            return items, complete
        chunks = value.splitlines() if "\n" in value else value.split(";")
        lines = [chunk.strip() for chunk in chunks if chunk.strip() and not chunk.strip().startswith("#")]
        return [("req", line) for line in parse_strings(lines)], True

    own = get("metadata", "name")
    if own and NAME.fullmatch(own.strip()):
        out["names"].add(canonical(own.strip()))
    value = get("options", "install_requires")
    if value is not None:
        out["found"] = True
        out["items"], complete = parsed("install_requires", value)
        if not complete:
            out["complete"] = False
            _names_unread(out, "setup.cfg install_requires names a file that is not inside the project")
        _count_names(out, out["items"], "setup.cfg install_requires")
    for key in ("setup_requires", "tests_require"):
        value = get("options", key)
        if value is not None:
            items, complete = parsed(key, value)
            if not complete:
                _names_unread(out, f"setup.cfg {key} names a file that is not inside the project")
            _count_names(out, items, f"setup.cfg {key}")
    if config.has_section("options.extras_require"):
        extras = config.options("options.extras_require")
        out["left_out"].append("setup.cfg extras_require (extras are not installed): " + ", ".join(sorted(extras))[:100])
        for extra in extras:
            items, complete = parsed(f"extras_require {extra}", config.get("options.extras_require", extra))
            if not complete:
                _names_unread(out, f"setup.cfg extras_require {extra} names a file that is not inside the project")
            _count_names(out, items, f"setup.cfg extras_require {extra}")
    links = get("options", "dependency_links")
    if links and links.strip():
        out["left_out"].append("setup.cfg dependency_links (links are not followed)")
    return out


class _Computed(Exception):
    """A value that setup.py computes in a way the reader does not follow."""


class _Opaque:
    """An argument of a call of one of setup.py's own functions that the reader does not carry into the function."""

    def __init__(self, text):
        self.text = text


OPENERS = {"open", "io.open", "codecs.open"}
WRAPPERS = {"list", "tuple", "sorted", "set", "frozenset"}
MUTATORS = {"append", "extend", "insert", "remove", "pop", "popitem", "clear", "sort", "reverse", "update", "add",
            "discard", "setdefault", "difference_update", "intersection_update", "symmetric_difference_update",
            "appendleft", "extendleft", "rotate", "__init__", "__setitem__", "__delitem__", "__setattr__", "__delattr__",
            "__iadd__", "__imul__", "__ior__", "__iand__", "__isub__", "__ixor__"}
# Calls that never change what they are given; any other call might (a helper that appends platform extras).
PURE = {"len", "list", "tuple", "sorted", "set", "frozenset", "str", "repr", "print", "isinstance", "any", "all",
        "enumerate", "zip", "map", "filter", "min", "max", "sum", "reversed", "iter", "dict", "bool"}
# Calls whose value holds what their arguments hold (a shallow copy of a dict shares the lists in it).
COPIES = {"dict", "list", "tuple", "set", "frozenset", "sorted", "reversed", "iter", "next", "copy", "deepcopy", "zip",
          "map", "filter", "enumerate", "chain"}
# Calls that can bind or change any name of setup.py: exec() and eval() in its own namespace, and the namespace itself.
REBINDERS = {"exec", "eval", "globals", "locals", "vars", "setattr", "delattr"}
# Methods whose result is always a new value (a string, a list of new strings, a number), whatever they are called
# on, unless setup.py defines a method of that name itself.
FRESH_METHODS = {"read", "readline", "readlines", "read_text", "read_bytes", "splitlines", "split", "rsplit", "strip",
                 "lstrip", "rstrip", "decode", "encode", "lower", "upper", "casefold", "title", "replace", "format",
                 "startswith", "endswith", "count", "find", "rfind", "partition", "rpartition", "join", "joinpath",
                 "exists", "is_file", "isfile", "isdir", "dirname", "basename", "abspath", "realpath", "normpath"}
# For the words fallback (_setup_words): modules setup.py may import without bringing in the project's requirement
# lists (the standard library aside), names of a module of the project's own that it may import (its version and
# the like), and calls after which setup.py's own text no longer shows what it could declare.
BUILD_HELPERS = {"setuptools", "distutils", "pkg_resources", "wheel", "setuptools_scm", "versioneer", "Cython",
                 "numpy", "pybind11", "setuptools_rust", "cffi", "torch", "skbuild", "packaging", "tomli", "toml",
                 "jupyter_packaging"}
METADATA_NAMES = {"__version__", "version", "VERSION", "__version_info__", "version_info", "__author__", "__email__",
                  "__license__", "__url__", "__description__", "__title__", "__doc__", "__copyright__",
                  "__maintainer__", "__summary__", "__uri__"}
RUNS_CODE = {"exec", "eval", "compile", "__import__", "import_module", "run_path", "run_module", "execfile"}
LISTS_FOLDERS = {"glob", "iglob", "listdir", "walk", "scandir", "iterdir", "rglob"}
WORD = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]*")
MAX_WORDS_BYTES = 5_000_000
# Modules whose setup() builds a package: a setup.py that calls one of them is a packaging script.
SETUP_MODULES = ("setuptools", "distutils.core", "numpy.distutils.core", "skbuild", "cx_Freeze")
# Keywords that make a call of a function named setup a packaging one, whoever's setup it is (so is a call that
# unpacks a mapping into it): a setup.py with neither such a call nor a call of a build helper's setup() is no
# packaging script, and is ignored, as pip ignores it.
PACKAGING_KEYWORDS = {"install_requires", "packages", "name", "version", "py_modules", "ext_modules",
                      "extras_require", "setup_requires", "tests_require"}
# Prefixes of requirements-file lines that are not requirements by name: a filter that drops only these lines (and
# blank ones) keeps every line the runner would install.
SKIPPED_PREFIXES = ("#", "-", "git+", "hg+", "svn+", "bzr+", "http://", "https://", "file:")
_IMPORTED, _DEFINED = object(), object()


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


def _names(node):
    """Every name an expression mentions."""
    return {sub.id for sub in ast.walk(node) if isinstance(sub, ast.Name)}


def _string(node):
    return node.value if isinstance(node, ast.Constant) and isinstance(node.value, str) else None


def _constant(node):
    """Whether a bound value can never change: a number or string, or a tuple of them."""
    if isinstance(node, ast.Constant):
        return True
    if isinstance(node, ast.Tuple):
        return all(_constant(element) for element in node.elts)
    return False


class _Effects:
    """What setup.py may do, anywhere in the file (function and lambda bodies, class bodies, decorators and
    comprehensions included), to the values its names hold: change one in place ("mutated": append(), +=, item
    assignment, even a mention of a list's append), hand it to a call that might ("passed"), or bind a name in a way
    a scope's own statements do not show ("rebound": global, :=).  A change reaches every name that may hold the
    same value (`a = b`, `a = {"k": b}`, `a = b["k"]`, `a = b.get("k")`, `for a in b`, a default argument, a function
    that returns it).  "anything" says why no name can be trusted at all (exec() of a string in setup.py's own
    namespace, globals(), setattr())."""

    def __init__(self, tree, is_setup):
        self.parent = {}
        self.mutated, self.passed, self.rebound = set(), set(), set()
        self.anything = None
        self.is_setup = is_setup
        # Names setup.py binds itself: what calling one returns may be a value of setup.py's (a function of its own
        # that returns a list); what a builtin or an imported function returns is new, unless it is given one.
        self.bound = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.Name) and isinstance(node.ctx, (ast.Store, ast.Del)):
                self.bound.add(node.id)
            elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                self.bound.add(node.name)
            elif isinstance(node, ast.arg):
                self.bound.add(node.arg)
        for node in ast.walk(tree):
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                for sub in ast.walk(node):
                    if isinstance(sub, ast.Return) and sub.value is not None:
                        self.link(node.name, self.references(sub.value))
            elif isinstance(node, ast.ClassDef):
                # A class holds what its body binds, and its instances (`self`, `cls`) hold it too.
                members = set()
                for statement in node.body:
                    members |= {sub.id for sub in ast.walk(statement)
                                if isinstance(sub, ast.Name) and isinstance(sub.ctx, ast.Store)}
                    if isinstance(statement, (ast.FunctionDef, ast.AsyncFunctionDef)):
                        members.add(statement.name)
                        first = (statement.args.posonlyargs + statement.args.args)[:1]
                        members |= {argument.arg for argument in first}
                self.link(node.name, members)
        for node in ast.walk(tree):
            self.visit(node)
        self.mutated = self.close(self.mutated)
        self.passed = self.close(self.passed)

    def find(self, name):
        root = name
        while self.parent.get(root, root) != root:
            root = self.parent[root]
        while self.parent.get(name, name) != root:
            self.parent[name], name = root, self.parent[name]
        return root

    def link(self, name, others):
        self.parent.setdefault(name, name)
        for other in others:
            self.parent.setdefault(other, other)
            first, second = self.find(name), self.find(other)
            if first != second:
                self.parent[first] = second

    def close(self, names):
        groups = {}
        for name in list(self.parent):
            groups.setdefault(self.find(name), set()).add(name)
        out = set(names)
        for name in names:
            if name in self.parent:
                out |= groups[self.find(name)]
        return out

    def references(self, node, depth=0):
        """Names whose value the value of `node` may be or hold."""
        if depth > 200:
            raise _Computed("an expression nested too deeply")
        if isinstance(node, ast.Name):
            return {node.id}
        if isinstance(node, ast.Call):
            if isinstance(node.func, ast.Name):
                out = {node.func.id} if node.func.id in self.bound else set()
            elif isinstance(node.func, ast.Attribute) and node.func.attr in FRESH_METHODS \
                    and node.func.attr not in self.bound:
                out = set()
            else:
                out = self.references(node.func, depth + 1)
            if (dotted(node.func) or "").rpartition(".")[2] in COPIES:
                for argument in [*node.args, *(keyword.value for keyword in node.keywords)]:
                    out |= self.references(argument, depth + 1)
            return out
        if isinstance(node, (ast.Constant, ast.JoinedStr, ast.Compare, ast.UnaryOp)):
            return set()
        out = set()
        for child in ast.iter_child_nodes(node):   # containers, subscripts, attributes, operators, conditionals
            if isinstance(child, ast.expr):
                out |= self.references(child, depth + 1)
            elif isinstance(child, ast.comprehension):
                out |= self.references(child.iter, depth + 1)
        return out

    def target(self, target, value, change=False):
        references = self.references(value) if value is not None else set()
        for sub in ast.walk(target):
            if isinstance(sub, ast.Name) and isinstance(sub.ctx, (ast.Store, ast.Del)):
                self.link(sub.id, references)
                if change:
                    self.mutated.add(sub.id)
            elif isinstance(sub, (ast.Subscript, ast.Attribute)) and isinstance(sub.ctx, (ast.Store, ast.Del)):
                names = _names(sub.value)
                self.mutated |= names
                for name in names:
                    self.link(name, references)

    def visit(self, node):
        if isinstance(node, (ast.Assign, ast.AugAssign)) or (isinstance(node, ast.AnnAssign) and node.value is not None):
            for target in (node.targets if isinstance(node, ast.Assign) else [node.target]):
                self.target(target, node.value, isinstance(node, ast.AugAssign))
        elif isinstance(node, (ast.For, ast.AsyncFor, ast.comprehension)):
            self.target(node.target, node.iter)
        elif isinstance(node, (ast.With, ast.AsyncWith)):
            for item in node.items:
                if item.optional_vars is not None:
                    self.target(item.optional_vars, item.context_expr)
        elif isinstance(node, ast.Delete):
            for target in node.targets:
                self.target(target, None, True)
        elif isinstance(node, ast.NamedExpr):
            self.rebound.add(node.target.id)
            self.link(node.target.id, self.references(node.value))
        elif isinstance(node, (ast.Global, ast.Nonlocal)):
            self.rebound.update(node.names)
        elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.Lambda)):
            arguments = node.args
            positional = arguments.posonlyargs + arguments.args
            pairs = list(zip(positional[len(positional) - len(arguments.defaults):], arguments.defaults))
            pairs += [(a, d) for a, d in zip(arguments.kwonlyargs, arguments.kw_defaults) if d is not None]
            for parameter, default in pairs:
                self.link(parameter.arg, self.references(default))
        elif isinstance(node, ast.Attribute):
            if node.attr in MUTATORS:
                self.mutated |= _names(node.value)
            elif node.attr in ("__dict__", "__globals__"):
                self.anything = f"setup.py reaches names through {node.attr}"
        elif isinstance(node, ast.Call):
            name = dotted(node.func) or ""
            last = name.rpartition(".")[2]
            if last in REBINDERS:
                namespace = len(node.args) > 1 or any(keyword.arg in ("globals", "locals") for keyword in node.keywords)
                if last not in ("exec", "eval") or not namespace:
                    self.anything = f"setup.py calls {last}(), which can bind or change any of its names"
                    return
            constant_method = isinstance(node.func, ast.Attribute) and isinstance(node.func.value, ast.Constant)
            if self.is_setup(node) or (name == last and last in PURE) or constant_method:   # ", ".join(x) changes no x
                return
            for argument in [*node.args, *(keyword.value for keyword in node.keywords)]:
                self.passed |= _names(argument)


class _Scope:
    """Names a body binds (module level, or a function's own), seen through if/with/try blocks; a name bound in a
    loop, by unpacking, by an except clause or a match pattern, or changed with += or del counts as computed, and a
    function or class counts as a binding of its name."""

    def __init__(self, body, params=None):
        self.values = {}
        self.changed = set()
        self.functions = {}
        self.withs = {}              # name: the with statements that bind it (`with open(...) as f`)
        self.star = False            # `from module import *` can bind any name
        self.params = dict(params or {})
        self._walk(body, loop=False)

    def _bind(self, name, value, loop):
        if loop:
            self.changed.add(name)
        else:
            self.values.setdefault(name, []).append(value)

    def _walk(self, body, loop):
        for statement in body:
            if isinstance(statement, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                if isinstance(statement, ast.FunctionDef):
                    self.functions.setdefault(statement.name, statement)
                self._bind(statement.name, _DEFINED, loop)
            elif isinstance(statement, ast.Assign):
                for target in statement.targets:
                    if isinstance(target, ast.Name):
                        self._bind(target.id, statement.value, loop)
                    else:
                        for sub in ast.walk(target):
                            if isinstance(sub, ast.Name):
                                self.changed.add(sub.id)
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
                        self.withs.setdefault(item.optional_vars.id, []).append((statement, item.context_expr))
                    elif item.optional_vars is not None:
                        for sub in ast.walk(item.optional_vars):
                            if isinstance(sub, ast.Name):
                                self.changed.add(sub.id)
                self._walk(statement.body, loop)
            elif isinstance(statement, ast.If):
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
                for case in statement.cases:
                    for sub in ast.walk(case.pattern):
                        for name in (getattr(sub, "name", None), getattr(sub, "rest", None)):
                            if isinstance(name, str):
                                self.changed.add(name)
                    self._walk(case.body, loop)


def _keeps_line(node, var):
    """Whether `node` is the line `var` at most stripped of whitespace, decoded, or cut at a comment
    (`line.strip()`, `line.split("#")[0].strip()`), so that it is the requirement pip would read on that line."""
    for _ in range(20):
        if isinstance(node, ast.Name):
            return node.id == var
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and not node.keywords:
            attr, args = node.func.attr, node.args
            if attr in ("strip", "rstrip", "lstrip") and (not args or (len(args) == 1 and _string(args[0]) is not None
                                                                       and not _string(args[0]).strip())):
                node = node.func.value
                continue
            if attr == "decode" and len(args) <= 1 and all(_string(a) is not None for a in args):
                node = node.func.value
                continue
            return False
        if isinstance(node, ast.Subscript) and isinstance(node.slice, ast.Constant) and node.slice.value == 0 \
                and isinstance(node.value, ast.Call) and isinstance(node.value.func, ast.Attribute):
            call = node.value
            if call.func.attr in ("split", "partition") and 1 <= len(call.args) <= 2 and not call.keywords \
                    and _string(call.args[0]) in ("#", " #") and all(_constant(a) for a in call.args[1:]):
                node = call.func.value
                continue
        return False
    return False


def _drops_only(node, var):
    """Whether a condition on the line `var` keeps every line that holds a requirement: it may drop blank lines and
    lines that start with # or - or a URL or VCS prefix (SKIPPED_PREFIXES), nothing else."""
    if isinstance(node, ast.BoolOp) and isinstance(node.op, ast.And):
        return all(_drops_only(value, var) for value in node.values)
    if _keeps_line(node, var):
        return True
    if isinstance(node, ast.Call) and dotted(node.func) == "len" and len(node.args) == 1 and _keeps_line(node.args[0], var):
        return True
    if isinstance(node, ast.Compare) and len(node.ops) == 1:
        subject, other = node.left, node.comparators[0]
        if isinstance(subject, ast.Constant):
            subject, other = other, subject
        measured = _keeps_line(subject, var) or (isinstance(subject, ast.Call) and dotted(subject.func) == "len"
                                                 and len(subject.args) == 1 and _keeps_line(subject.args[0], var))
        return measured and isinstance(other, ast.Constant) and other.value in ("", 0, None, "\n") and \
            isinstance(node.ops[0], (ast.NotEq, ast.Gt, ast.IsNot))
    if isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.Not):
        test = node.operand
        if isinstance(test, ast.Call) and isinstance(test.func, ast.Attribute) and test.func.attr == "startswith" \
                and len(test.args) == 1 and not test.keywords and _keeps_line(test.func.value, var):
            prefixes = test.args[0].elts if isinstance(test.args[0], ast.Tuple) else [test.args[0]]
            texts = [_string(prefix) for prefix in prefixes]
            return bool(texts) and all(text is not None and text.startswith(SKIPPED_PREFIXES) for text in texts)
    return False


def _line_function(node, kind):
    """Whether `node`, given to filter() ("filter") or map() ("map") over a file's lines, keeps every line that holds
    a requirement and changes no line beyond stripping it."""
    name = dotted(node)
    if kind == "filter" and ((isinstance(node, ast.Constant) and node.value is None)
                             or name in ("bool", "len", "str.strip", "str.rstrip", "str.lstrip")):
        return True
    if kind == "map" and name in ("str.strip", "str.rstrip", "str.lstrip"):
        return True
    if isinstance(node, ast.Lambda):
        arguments = node.args
        if len(arguments.args) == 1 and not (arguments.posonlyargs or arguments.kwonlyargs or arguments.vararg
                                             or arguments.kwarg or arguments.defaults):
            var = arguments.args[0].arg
            return _drops_only(node.body, var) if kind == "filter" else _keeps_line(node.body, var)
    return False


class _SetupPy:
    """setup.py's requirement arguments, read with ast (never run).  `root` is the copy, `folder` the folder of the
    copy that holds this setup.py (paths in it are relative to that folder)."""

    def __init__(self, root, folder, module, is_setup):
        self.root, self.folder = root, folder
        self.effects = _Effects(module, is_setup)
        self.module = _Scope(module.body)
        self.tree = module

    def lookup(self, name, scopes, kind="value", at=None):
        """The node bound to `name`, seen from `scopes` (innermost first).  kind "value": a list, dict or file that
        the reader follows, which nothing may change in place or hand to a call that could; kind "path": a string,
        which only a new binding could change.  A name bound more than once counts only where the use `at` sits in
        the body of a with statement of the innermost scope that binds it (`with open(...) as f:` twice) and does
        not bind it again."""
        effects = self.effects
        if effects.anything:
            raise _Computed(effects.anything)
        if name in effects.rebound or (kind == "value" and name in effects.mutated):
            raise _Computed(f"{name} is changed after it is bound, or bound in a loop")
        for scope in scopes:
            if name in scope.params:
                value = scope.params[name]
            elif name in scope.changed:
                raise _Computed(f"{name} is changed after it is bound, or bound in a loop")
            elif scope.star:
                raise _Computed(f"setup.py imports * from a module, which could bind {name}")
            elif name in scope.values:
                values = scope.values[name]
                value = values[0] if len(values) == 1 else (self.within(name, scope, at) if scope is scopes[0] else None)
                if value is None:
                    raise _Computed(f"{name} is bound more than once")
                if value is _IMPORTED:
                    raise _Computed(f"{name} is imported from elsewhere")
                if value is _DEFINED:
                    raise _Computed(f"{name} is a function or class of setup.py")
            else:
                continue
            if isinstance(value, _Opaque):
                raise _Computed(f"{name} is an argument the reader does not follow ({value.text})")
            if kind == "value" and name in effects.passed and not _constant(value):
                raise _Computed(f"{name} is passed to a function that could change it")
            return value
        raise _Computed(f"{name} is not bound in setup.py")

    @staticmethod
    def within(name, scope, at):
        """The value of the with statement in `scope` whose body holds the node `at` and binds `name`, or None."""
        if at is None or not hasattr(at, "lineno"):
            return None
        where = (at.lineno, at.col_offset)
        for statement, value in scope.withs.get(name, []):
            start = (statement.body[0].lineno, statement.body[0].col_offset)
            if start <= where <= (statement.end_lineno, statement.end_col_offset) and not any(
                    isinstance(n, ast.Name) and n.id == name and isinstance(n.ctx, (ast.Store, ast.Del))
                    for body in statement.body for n in ast.walk(body)):
                return value
        return None

    def function(self, name, scopes):
        """The def of setup.py that a call of `name` runs, seen from `scopes`, or None when `name` is not one of its
        functions; raises _Computed when it is one but could be bound to something else as well."""
        for scope in scopes:
            if name in scope.params:
                return None
            values = scope.values.get(name)
            if values:
                if not any(value is _DEFINED for value in values):
                    return None
                if len(values) > 1 or name in self.effects.rebound or name not in scope.functions:
                    raise _Computed(f"{name} is bound more than once")
                if self.effects.anything:
                    raise _Computed(self.effects.anything)
                return scope.functions[name]
        return None

    def requirements(self, node, scopes, depth=0):
        """([("req", text) | ("file", path)], [left-out notes]) for an install_requires value; raises _Computed."""
        if depth > 30:
            raise _Computed("the value is nested too deeply")
        if isinstance(node, ast.Constant) and isinstance(node.value, str):
            return [("req", line) for line in parse_strings([node.value])], []
        if isinstance(node, (ast.List, ast.Tuple)):
            items, notes = [], []
            for element in node.elts:
                if isinstance(element, ast.Constant) and isinstance(element.value, str):
                    items += [("req", line) for line in parse_strings([element.value])]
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
            return self.requirements(self.lookup(node.id, scopes, at=node), scopes, depth + 1)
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
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
            function = self.function(node.func.id, scopes)
            if function is not None:
                kind, value = self.function_value(function, node, scopes, depth + 1)
                return value if kind == "items" else ([("file", value[0])], [])
        found = self.read(node, scopes, depth + 1)
        if found is not None:
            return [("file", found[0])], []
        raise _Computed("computed in a way the reader does not follow")

    def extras(self, node, scopes, depth=0):
        """The requirements of every extra in an extras_require value (a dict literal, dict(...) or a name bound to
        one), as requirements() gives them; raises _Computed."""
        if depth > 10:
            raise _Computed("the value is nested too deeply")
        if isinstance(node, ast.Name):
            return self.extras(self.lookup(node.id, scopes, at=node), scopes, depth + 1)
        if isinstance(node, ast.Dict) and all(key is not None for key in node.keys):
            values = node.values
        elif isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == "dict" and not node.args \
                and all(keyword.arg for keyword in node.keywords):
            values = [keyword.value for keyword in node.keywords]
        else:
            raise _Computed("computed in a way the reader does not follow")
        items, notes = [], []
        for value in values:
            more, why = self.requirements(value, scopes, depth + 1)
            items += more
            notes += why
        return items, notes

    def read(self, node, scopes, depth):
        """(path, shape) when `node` takes the lines of one requirements file inside the project, shape being what
        it gives: "file" (a file object, which gives its lines when iterated), "text" or "lines"; None when it reads
        no file.  Only line by line counts: the text split at line ends (`.splitlines()`, `.split("\\n")`,
        `.readlines()`, iterating the file), each line at most stripped or cut at a comment, and lines dropped only
        when blank or when they start with # or - (_keeps_line, _drops_only).  Raises _Computed for a file it cannot
        name and for a read that does anything else with the file (json.load, a parser, a changed line)."""
        if depth > 60:
            raise _Computed("the value is nested too deeply")

        def inner(child, shapes):
            found = self.read(child, scopes, depth + 1)
            if found is not None and found[1] not in shapes:
                raise _Computed(f"{_show(node)} does not take the file's lines")
            return found

        if isinstance(node, ast.Call) and dotted(node.func) in OPENERS:
            if not self.reading(node, mode_index=1):
                raise _Computed(f"opens a file in a way the reader does not follow ({_show(node)})")
            target = node.args[0] if node.args else next((k.value for k in node.keywords if k.arg == "file"), None)
            if target is None:
                return None
            return self.checked(self.path(target, scopes, depth + 1)), "file"
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute):
            attr, args, keywords, receiver = node.func.attr, node.args, node.keywords, node.func.value
            plain = not keywords
            texts = [_string(a) for a in args]
            if attr == "readlines" and not args and plain:
                found = inner(receiver, ("file",))
                return found and (found[0], "lines")
            if (attr == "splitlines" and len(args) <= 1 and plain) or \
                    (attr == "split" and texts in (["\n"], ["\r\n"]) and plain):
                found = inner(receiver, ("text",))
                return found and (found[0], "lines")
            if (attr in ("strip", "rstrip", "lstrip") and plain and all(t is not None and not t.strip() for t in texts)
                    and len(args) <= 1) or (attr == "decode" and len(args) <= 1 and plain and None not in texts):
                found = inner(receiver, ("text",))
                return found and (found[0], "text")
            if attr == "read" and not args and plain:
                found = inner(receiver, ("file",))
                return found and (found[0], "text")
            if attr in ("read_text", "read_bytes") and not args and all(k.arg in ("encoding", "errors") for k in keywords):
                return self.checked(self.path(receiver, scopes, depth + 1)), "text"
            if attr == "open" and self.reading(node, mode_index=0):
                return self.checked(self.path(receiver, scopes, depth + 1)), "file"
            return None
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id in WRAPPERS \
                and len(node.args) == 1 and not node.keywords:
            found = inner(node.args[0], ("lines", "file"))
            return found and (found[0], "lines")
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id in ("filter", "map") \
                and len(node.args) == 2 and not node.keywords:
            found = inner(node.args[1], ("lines", "file"))
            if found is not None and not _line_function(node.args[0], node.func.id):
                raise _Computed(f"{node.func.id}() changes or drops lines in a way the reader does not follow "
                                f"({_show(node.args[0])})")
            return found and (found[0], "lines")
        if isinstance(node, (ast.ListComp, ast.GeneratorExp, ast.SetComp)):
            if len(node.generators) != 1 or node.generators[0].is_async or \
                    not isinstance(node.generators[0].target, ast.Name):
                return None
            generator = node.generators[0]
            found = inner(generator.iter, ("lines", "file"))
            var = generator.target.id
            if found is not None and not (_keeps_line(node.elt, var) and all(_drops_only(c, var) for c in generator.ifs)):
                raise _Computed(f"changes or drops lines in a way the reader does not follow ({_show(node)})")
            return found and (found[0], "lines")
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
            function = self.function(node.func.id, scopes)
            if function is None:
                return None
            kind, value = self.function_value(function, node, scopes, depth + 1)
            if kind != "file":
                raise _Computed(f"{node.func.id}() returns a list, not the lines of a file")
            return value
        if isinstance(node, ast.Name):
            return self.read(self.lookup(node.id, scopes, at=node), scopes, depth + 1)
        return None

    @staticmethod
    def reading(call, mode_index):
        """Whether an open() call opens its file for reading only (its mode a constant without w, a, x or +)."""
        mode = call.args[mode_index] if len(call.args) > mode_index else \
            next((k.value for k in call.keywords if k.arg == "mode"), None)
        if mode is None:
            return True
        text = _string(mode)
        return text is not None and not set(text) & set("wax+")

    def function_value(self, function, call, scopes, depth):
        """("file", (path, shape)) or ("items", (items, notes)) for a call of one of setup.py's own functions.  The
        function may only bind names (with blocks included) before it returns one value, at its end; that value is
        read in the function's scope, its parameters bound to the call's arguments (a path or a constant; any other
        argument is not carried in).  Raises _Computed for anything else."""
        if depth > 30:
            raise _Computed("the value is nested too deeply")
        if any(isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)) for n in ast.walk(function)
               if n is not function):
            raise _Computed(f"{function.name}() defines functions of its own")
        arguments = function.args
        given = list(call.args)
        if any(isinstance(a, ast.Starred) for a in given) or any(k.arg is None for k in call.keywords):
            raise _Computed(f"{function.name}() is called with unpacked arguments")

        def bound(node):
            # An argument is a value of the caller's scope: only a path or a constant is carried into the function.
            try:
                return ast.Constant(self.path(node, scopes, depth + 1))
            except _Computed:
                pass
            if _constant(node) or (isinstance(node, (ast.List, ast.Tuple))
                                   and all(isinstance(e, ast.Constant) for e in node.elts)):
                return node
            return _Opaque(_show(node))

        positional = arguments.posonlyargs + arguments.args
        names = [a.arg for a in positional]
        params = dict(zip(names[len(names) - len(arguments.defaults):], arguments.defaults))
        params.update({a.arg: d for a, d in zip(arguments.kwonlyargs, arguments.kw_defaults) if d is not None})
        params.update({name: bound(node) for name, node in zip(names, given)})
        if arguments.vararg is not None:
            params[arguments.vararg.arg] = ast.Tuple(elts=[bound(node) for node in given[len(names):]], ctx=ast.Load())
        elif len(given) > len(names):
            raise _Computed(f"{function.name}() is called with more arguments than it takes")
        params.update({k.arg: bound(k.value) for k in call.keywords})
        value = _returned(function)
        inner = [_Scope(function.body, params), scopes[-1]]
        found = self.read(value, inner, depth + 1)
        if found is not None:
            return "file", found
        return "items", self.requirements(value, inner, depth + 1)

    def checked(self, path):
        found = inside(self.root, posixpath.join(self.folder, path) if self.folder else path)
        if found is None:
            raise _Computed(f"reads {path!r}, which is not a file inside the project")
        return found

    def path(self, node, scopes, depth=0):
        """The path, relative to setup.py's folder, that a path expression names (`os.path.join(here,
        "requirements.txt")`, `Path(__file__).parent / "req.txt"`); raises _Computed for one that is not constant."""
        if depth > 30:
            raise _Computed("a path nested too deeply")
        if isinstance(node, ast.Constant) and isinstance(node.value, str):
            return node.value
        if isinstance(node, ast.JoinedStr) and all(isinstance(v, ast.Constant) for v in node.values):
            return "".join(str(v.value) for v in node.values)
        if isinstance(node, ast.Name):
            if node.id == "__file__":
                return "setup.py"
            return self.path(self.lookup(node.id, scopes, kind="path", at=node), scopes, depth + 1)
        if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Div):
            return posixpath.join(self.path(node.left, scopes, depth + 1), self.path(node.right, scopes, depth + 1))
        if isinstance(node, ast.Attribute) and node.attr == "parent":
            return _parent(self.path(node.value, scopes, depth + 1))
        if isinstance(node, ast.Call):
            name = dotted(node.func) or ""
            last = name.rpartition(".")[2]
            if isinstance(node.func, ast.Attribute) and node.func.attr in ("resolve", "absolute") and not node.args:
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
                    value = self.lookup(value.id, scopes, at=value)
                if not isinstance(value, (ast.List, ast.Tuple)):
                    raise _Computed("a file path built from unpacked values")
                out += [self.path(v, scopes, depth + 1) for v in value.elts]
            else:
                out.append(self.path(argument, scopes, depth + 1))
        return out


def _returned(function):
    """The one value a function of setup.py returns: its body may bind names (with blocks included) and call
    things, and must end in that return (inside with blocks, if any); raises _Computed for any other shape."""
    if isinstance(function, ast.AsyncFunctionDef) or any(
            isinstance(n, (ast.Yield, ast.YieldFrom, ast.Await, ast.Global, ast.Nonlocal)) for n in ast.walk(function)):
        raise _Computed(f"{function.name}() computes its value")
    returns = [n for n in ast.walk(function) if isinstance(n, ast.Return)]
    if len(returns) != 1 or returns[0].value is None:
        raise _Computed(f"{function.name}() computes its value")
    plain = (ast.Assign, ast.AnnAssign, ast.Expr, ast.Import, ast.ImportFrom, ast.Pass)

    def straight(block):
        for statement in block:
            if isinstance(statement, (ast.With, ast.AsyncWith)):
                if not straight(statement.body):
                    return False
            elif not isinstance(statement, (*plain, ast.Return)):
                return False
        return True

    block = function.body
    while block and isinstance(block[-1], (ast.With, ast.AsyncWith)):
        block = block[-1].body
    if not straight(function.body) or not block or block[-1] is not returns[0]:
        raise _Computed(f"{function.name}() computes its value")
    return returns[0].value


def _parent(path):
    """The directory of a project-relative path, where "" is the project root and ".." the folder above it."""
    path = posixpath.normpath(path) if path not in ("", ".") else ""
    if path in ("", "."):
        return ".."
    if path == ".." or path.endswith("/.."):
        return path + "/.."
    return posixpath.dirname(path)


def _setup_callees(tree):
    """(names, dotted names) by which setup.py calls the setup() of a build helper (SETUP_MODULES), and the names
    among them that it also binds to something else (setup = mylog.setup, def setup(...), an import of another
    module's setup)."""
    names, dotted_names, bindings = set(), set(), set()
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom):
            for alias in node.names:
                bound = alias.asname or alias.name
                if not node.level and node.module in SETUP_MODULES and alias.name in ("setup", "*"):
                    names.add("setup" if alias.name == "*" else bound)
                    continue
                if not node.level and f"{node.module}.{alias.name}" in SETUP_MODULES:
                    dotted_names.add(f"{bound}.setup")
                if alias.name != "*":
                    bindings.add(bound)
        elif isinstance(node, ast.Import):
            for alias in node.names:
                if alias.asname:
                    if alias.name in SETUP_MODULES:
                        dotted_names.add(f"{alias.asname}.setup")
                else:
                    top = alias.name.split(".")[0]
                    dotted_names.update(f"{module}.setup" for module in SETUP_MODULES if module.split(".")[0] == top)
                bindings.add(alias.asname or alias.name.split(".")[0])
        elif isinstance(node, ast.Name) and isinstance(node.ctx, (ast.Store, ast.Del)):
            bindings.add(node.id)
        elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            bindings.add(node.name)
        elif isinstance(node, ast.arg):
            bindings.add(node.arg)
        elif isinstance(node, ast.ExceptHandler) and node.name:
            bindings.add(node.name)
        elif isinstance(node, (ast.MatchAs, ast.MatchStar)) and node.name:
            bindings.add(node.name)
        elif isinstance(node, ast.MatchMapping) and node.rest:
            bindings.add(node.rest)
    ambiguous = names & bindings
    return names - ambiguous, dotted_names, ambiguous


def _setup_calls(tree, is_setup, ambiguous):
    """([(call of setuptools' or distutils' setup(), the function it sits in or None)], whether setup.py also calls
    a name that it binds to that setup() and to something else)."""
    out, unsure = [], False
    stack = [(tree, None)]
    while stack:
        node, function = stack.pop()
        for child in reversed(list(ast.iter_child_nodes(node))):
            if isinstance(child, ast.Call):
                if is_setup(child):
                    out.append((child, function))
                elif isinstance(child.func, ast.Name) and child.func.id in ambiguous:
                    unsure = True
            stack.append((child, child if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef)) else function))
    return out, unsure


def read_setup_py(root, folder=""):
    """setup.py (in `folder` of the copy at `root`), read with ast and never run: {"found": whether a setup() of
    a build helper gets install_requires, "items", "left_out", "complete" (for install_requires), "names": the
    projects named by install_requires, extras_require, tests_require and setup_requires and the project's own name,
    "names_complete", "names_why": why they are not complete, "files": the requirements files they read}.  Calls of
    any other setup() are not read.  A file the reader cannot follow (nested too deeply for it, say) counts as
    computed, and so does a link that leads outside the copy.  A setup.py that is no packaging script (it calls no
    build helper's setup() and passes no packaging keyword, PACKAGING_KEYWORDS, to any setup() call: a helper
    script or test fixture that happens to be called setup.py) declares nothing: "ignored" then says so."""
    try:
        return _read_setup_py(root, folder)
    except TimeUp:
        raise
    except Exception as error:   # RecursionError, MemoryError, or a shape the reader did not expect
        out = _reading()
        note = f"setup.py could not be read ({type(error).__name__})"
        out.update(complete=False, left_out=[note])
        _names_unread(out, note)
        return out


def _read_setup_py(root, folder):
    out = _reading()

    def unread(note):
        out["complete"] = False
        out["left_out"].append(note)
        _names_unread(out, note)
        return out

    found = inside(root, posixpath.join(folder, "setup.py") if folder else "setup.py")
    if found is None:
        return unread("setup.py is not a file inside the copy (a link that leads outside it, say)")
    try:
        with open(os.path.join(root, found), "rb") as handle:
            data = handle.read(MAX_SOURCE + 1)
        if len(data) > MAX_SOURCE:
            raise ValueError("too large")
        tree = ast.parse(_decode(data))
    except (OSError, SyntaxError, ValueError, RecursionError, MemoryError):
        return unread("setup.py could not be parsed")
    _read_setup_tree(root, folder, tree, out, unread)
    if out.get("ignored"):
        return out
    if not out["names_complete"]:
        # The names still count in full when setup.py's own text shows every word its lists could hold.
        words, why = _setup_words(root, folder, tree)
        if why is None:
            out["names"] |= words
            out.update(names_complete=True, names_why=[])
        else:
            out["names_why"].append(f"and its text does not show every name it could declare: {why}")
    return out


def _packaging_call(node):
    """Whether `node` calls a function named setup with a packaging keyword (PACKAGING_KEYWORDS) or a mapping
    unpacked into it, whoever's setup() it is."""
    if not isinstance(node, ast.Call):
        return False
    func = node.func
    named = func.id if isinstance(func, ast.Name) else func.attr if isinstance(func, ast.Attribute) else None
    return named == "setup" and any(k.arg is None or k.arg in PACKAGING_KEYWORDS for k in node.keywords)


def _read_setup_tree(root, folder, tree, out, unread):
    names, dotted_names, ambiguous = _setup_callees(tree)

    def is_setup(call):
        return (isinstance(call.func, ast.Name) and call.func.id in names) or dotted(call.func) in dotted_names

    calls, unsure = _setup_calls(tree, is_setup, ambiguous)
    if not calls and not unsure:
        if not any(_packaging_call(node) for node in ast.walk(tree)):
            out["ignored"] = (f"{posixpath.join(folder, 'setup.py')}: ignored, as no packaging script: it calls no "
                              "setup() of a build helper and passes no packaging keyword to any setup()")
            return out
        return unread("setup.py passes packaging keywords to a setup() that is no build helper's the reader knows")
    try:
        reader = _SetupPy(root, folder, tree, is_setup)
    except _Computed as error:
        return unread(f"setup.py: {error}")
    if unsure:
        unread("setup.py calls setup through a name that it also binds to something else")
    if not calls:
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
                _names_unread(out, notes[-1])
                continue
            for key, value in mapping.items():
                keywords.setdefault(key, value)
        if "extras_require" in keywords:
            notes.append("extras_require (extras are not installed)")
        if "dependency_links" in keywords:
            notes.append("dependency_links (links are not followed)")
        if "install_requires" in keywords:
            values.append((keywords["install_requires"], scopes))
        own = _string(keywords.get("name"))
        if own and NAME.fullmatch(own.strip()):
            out["names"].add(canonical(own.strip()))
        for key in ("extras_require", "tests_require", "setup_requires"):
            if key not in keywords:
                continue
            try:
                items, why = (reader.extras if key == "extras_require" else reader.requirements)(keywords[key], scopes)
            except _Computed as error:
                notes.append(f"{key}={_show(keywords[key])}: {error}")
                _names_unread(out, notes[-1])
                continue
            notes += [f"{key} item {w}" for w in why]
            if why:
                _names_unread(out, f"{key} item {why[0]}")
            _count_names(out, items, key)
    for node, scopes in values:
        out["found"] = True
        try:
            items, why = reader.requirements(node, scopes)
        except _Computed as error:
            notes.append(f"install_requires={_show(node)}: {error}")
            out["complete"] = False
            _names_unread(out, notes[-1])
            continue
        notes += [f"install_requires item {w}" for w in why]
        if why:
            out["complete"] = False
            _names_unread(out, f"install_requires item {why[0]}")
        _count_names(out, items, "install_requires")
        if out["items"] and items != out["items"]:
            notes.append("setup() is called more than once with different install_requires; the first is kept")
            out["complete"] = False
            continue
        out["items"] = items
    out["left_out"] = list(dict.fromkeys(out["left_out"] + notes))
    return out


def _added(node, depth=0):
    """The parts of a chain of `+` (strings, and None for each part that is not a string literal)."""
    if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Add) and depth < 50:
        return _added(node.left, depth + 1) + _added(node.right, depth + 1)
    return [node.value if isinstance(node, ast.Constant) and isinstance(node.value, str) else None]


def _metadata_use(name, parents):
    """Whether a use of an imported module's name only reads its version or the like (`pkg.about.__version__`)."""
    node = name
    while isinstance(parents.get(node), ast.Attribute):
        node = parents[node]
    called = isinstance(parents.get(node), ast.Call) and parents[node].func is node
    return node is not name and node.attr in METADATA_NAMES and not called


def _setup_words(root, folder, tree):
    """(names, None) or (None, why): for a setup.py whose requirement lists the reader cannot follow, a list of
    names that holds every project they could name, for `guess` to leave alone.  Every word of setup.py's strings
    counts, and every word of the files inside the project that its strings name (a file, a folder of files, or a
    pattern such as "requirements/{}.txt"); a README's words come along, which costs guesses, never soundness.  None
    when setup.py could take names from somewhere its text does not show: running code (exec, eval, an import by
    name), listing folders, or importing from a module that is neither the standard library nor a build helper
    (BUILD_HELPERS), beyond names such as its version (METADATA_NAMES).  Only files and folders inside the copy
    are read, and a pattern that is absolute or climbs out with ".." is not followed."""
    import glob
    import itertools
    parents = {child: node for node in ast.walk(tree) for child in ast.iter_child_nodes(node)}
    loads = {}
    for node in ast.walk(tree):
        if isinstance(node, ast.Name) and isinstance(node.ctx, ast.Load):
            loads.setdefault(node.id, []).append(node)
    texts, patterns = [], []
    for node in ast.walk(tree):
        if isinstance(node, ast.Call):
            last = node.func.attr if isinstance(node.func, ast.Attribute) else \
                node.func.id if isinstance(node.func, ast.Name) else ""
            if last in RUNS_CODE:
                return None, f"setup.py runs code it does not show ({last}())"
            if last in LISTS_FOLDERS:
                return None, f"setup.py lists folders ({last}())"
        elif isinstance(node, ast.Import):
            for alias in node.names:
                top = alias.name.split(".")[0]
                bound = alias.asname or top
                if top not in STDLIB and top not in BUILD_HELPERS and not all(
                        _metadata_use(n, parents) for n in loads.get(bound, ())):
                    return None, f"setup.py imports {alias.name}"
        elif isinstance(node, ast.ImportFrom):
            top = (node.module or "").split(".")[0]
            if (node.level or top not in STDLIB | BUILD_HELPERS) and \
                    not all(alias.name in METADATA_NAMES for alias in node.names):
                return None, f"setup.py imports names from {'.' * node.level}{node.module or ''}"
        elif isinstance(node, ast.Constant) and isinstance(node.value, str):
            texts.append(node.value)
        elif isinstance(node, ast.JoinedStr):
            patterns.append("".join(glob.escape(v.value) if isinstance(v, ast.Constant) else "*" for v in node.values))
        elif isinstance(node, ast.BinOp) and isinstance(node.op, ast.Add):
            # here + '/pinned.lst', 'pinned' + '.lst': the parts it does not know stand for anything.
            parts = _added(node)
            if any(isinstance(part, str) for part in parts):
                patterns.append("".join(glob.escape(part) if isinstance(part, str) else "*" for part in parts))
    for text in texts:
        if re.search(r"\{[^{}]*\}|%[(\w]", text):
            patterns.append(re.sub(r"\{[^{}]*\}|%(?:\([^)]*\))?[-#0 +]*\d*(?:\.\d+)?[a-zA-Z]", "*", glob.escape(text)))
    # A pattern that starts with a folder it does not know (f"{here}/pinned.lst") names a file of setup.py's own
    # folder too, the usual meaning of `here`.
    patterns += [re.sub(r"^(?:\*+/+)+", "", pattern) for pattern in patterns if re.match(r"\*+/", pattern)]
    real_root = os.path.realpath(root)
    files, size, words = set(), 0, set()
    candidates = [posixpath.join(base, text) for text in texts if text.strip() and "\0" not in text and len(text) < 300
                  for base in dict.fromkeys([folder, ""])]
    for pattern in patterns:
        if not pattern or len(pattern) >= 300 or "\0" in pattern:
            continue
        if pattern.startswith(("/", "\\", "~")) or re.match(r"[A-Za-z]:", pattern) or \
                ".." in re.split(r"[/\\]", pattern):
            continue    # outside the copy, where nothing is read
        for base in dict.fromkeys([folder, ""]):
            _tick()
            found = glob.iglob(posixpath.join(base, pattern) if base else pattern, root_dir=real_root)
            candidates += [name.replace(os.sep, "/") for name in itertools.islice(found, 200)]
    for candidate in candidates:
        _tick()
        found = inside(root, candidate)
        if found:
            files.add(found)
        elif _inside_folder(root, candidate) and posixpath.normpath(candidate) not in ("", ".", ".."):
            full = os.path.realpath(os.path.join(real_root, candidate))
            for directory, dirs, names in os.walk(full):
                _tick()
                dirs[:] = [d for d in dirs if d not in ENVIRONMENT_DIRS]
                for name in names:
                    found = inside(root, os.path.relpath(os.path.join(directory, name), real_root))
                    if found:
                        files.add(found)
                if len(files) > MAX_DECLARATIONS:
                    return None, "setup.py names more files than the reader reads"
    for found in sorted(files):
        try:
            size += os.path.getsize(os.path.join(real_root, found))
            if size > MAX_WORDS_BYTES:
                return None, "setup.py names more files than the reader reads"
            with open(os.path.join(real_root, found), encoding="utf-8", errors="replace") as handle:
                texts.append(handle.read(MAX_SOURCE))
        except OSError:
            return None, f"setup.py names {found}, which could not be read"
    for text in texts:
        words.update(canonical(word) for word in WORD.findall(text))
    return words, None


def _mapping(reader, node, scopes, depth=0):
    """{keyword: value node} for setup(**node): a dict literal, dict(...) or a name bound to one."""
    if depth > 10:
        raise _Computed("nested too deeply")
    if isinstance(node, ast.Name):
        return _mapping(reader, reader.lookup(node.id, scopes, at=node), scopes, depth + 1)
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


# --- every project a repository declares, for a guess to leave alone ----------------------------------------------

REQUIREMENT_STEMS = {"requires", "reqs", "deps", "dependencies"}
REQUIREMENT_FOLDERS = {"requirements", "requirement", "reqs", "deps", "dependencies", "constraints"}
CONDA_FILES = {"environment.yml", "environment.yaml", "conda.yml", "conda.yaml"}
TEST_ENVIRONMENTS = {"tox.ini"}


def _requirements_file(path):
    """Whether a file of the copy is a requirements or constraints file by its name: a .txt, .in or .pip file named
    for requirements or constraints (requirements-dev.txt, constraints.txt, an egg-info's requires.txt) or kept in
    a requirements/ folder."""
    folder, _, name = path.rpartition("/")
    stem, dot, suffix = name.lower().rpartition(".")
    if not dot or suffix not in ("txt", "in", "pip"):
        return False
    return ("requirement" in stem or "constraint" in stem or stem in REQUIREMENT_STEMS
            or folder.rpartition("/")[2].lower() in REQUIREMENT_FOLDERS)


class _Declarations:
    """The projects a repository declares (declared_names)."""

    def __init__(self, root, copy):
        self.root, self.copy = root, copy
        self.names, self.complete, self.notes, self.ignored = set(), True, [], []
        self.queue, self.seen = deque(), set()
        self.setups = {}
        self.configs = {path.rpartition("/")[0] for path in copy.all if path.rpartition("/")[2] == "setup.cfg"}

    def setup_py(self, folder):
        """read_setup_py for `folder`, read once."""
        if folder not in self.setups:
            self.setups[folder] = read_setup_py(self.root, folder)
        return self.setups[folder]

    def builds(self, folder):
        """Whether `folder` holds setup.cfg or a setup.py that is a packaging script (read_setup_py)."""
        return folder in self.configs or (posixpath.join(folder, "setup.py") in self.copy.all
                                          and not self.setup_py(folder).get("ignored"))

    def unread(self, where, why):
        self.complete = False
        note = scrub(f"{where}: {why}")[:300]
        if note not in self.notes and len(self.notes) < 20:
            self.notes.append(note)

    def own(self, name):
        if isinstance(name, str) and NAME.fullmatch(name.strip()):
            self.names.add(canonical(name.strip()))

    def requirement(self, text, where):
        name = requirement_name(text) if isinstance(text, str) else None
        if name is None:
            self.unread(where, f"{str(text).strip()[:80]} names no project the reader can tell")
        else:
            self.names.add(name)

    def strings(self, value, where):
        """Each requirement string of a list in a TOML table; anything else there leaves the declarations unread."""
        if not isinstance(value, list):
            self.unread(where, "not a list of requirements")
            return
        for item in value:
            if isinstance(item, str):
                self.requirement(item, where)
            elif not (isinstance(item, dict) and "include-group" in item):
                self.unread(where, "an item that is not a requirement string")

    def table(self, value, where, skip=("python",)):
        """The keys of a TOML table that names projects as keys (Poetry's, a Pipfile's)."""
        if value is None:
            return
        if not isinstance(value, dict):
            self.unread(where, "not a table of requirements")
            return
        for name in value:
            if name.lower() not in skip:
                self.requirement(name, where)

    def refer(self, folder, path, where):
        found = inside(self.root, posixpath.join(folder, path) if folder else path) if isinstance(path, str) else None
        if found is None:
            self.unread(where, f"{str(path)[:80]} is not a file inside the copy")
        else:
            self.queue.append(("requirements", found))

    def text(self, path, limit=MAX_SOURCE):
        found = inside(self.root, path)
        try:
            if found is None or os.path.getsize(os.path.join(self.root, found)) > limit:
                raise OSError("not a regular file inside the copy, or too large")
            with open(os.path.join(self.root, found), encoding="utf-8-sig", errors="replace") as handle:
                return handle.read()
        except OSError:
            self.unread(path, "could not be read (not a file inside the copy, or too large)")
            return None

    def toml(self, path):
        """A TOML file of the copy, parsed; None (and the declarations unread) for one that is not a file inside the
        copy (a link that leads outside it, say) or that cannot be parsed."""
        found = inside(self.root, path)
        data = _toml(os.path.join(self.root, found)) if found is not None else None
        if not isinstance(data, dict):
            self.unread(path, "could not be parsed" if found is not None else "is not a file inside the copy")
            return None
        return data

    def read_all(self):
        for path in sorted(self.copy.all):
            folder, _, name = path.rpartition("/")
            if name == "pyproject.toml":
                self.queue.append(("pyproject", path))
            elif name in ("setup.py", "setup.cfg"):
                self.queue.append((name, folder))
            elif name in ("Pipfile", "Pipfile.lock", "poetry.lock", "pdm.lock", "uv.lock"):
                self.queue.append((name, path))
            elif name.lower() in CONDA_FILES:
                self.queue.append(("conda", path))
            elif name in TEST_ENVIRONMENTS:
                self.queue.append(("tox", path))
            elif _requirements_file(path):
                self.queue.append(("requirements", path))
        count = 0
        while self.queue:
            _tick()
            kind, path = self.queue.popleft()
            if (kind, path) in self.seen:
                continue
            self.seen.add((kind, path))
            count += 1
            if count > MAX_DECLARATIONS:
                self.unread("the repository", f"more than {MAX_DECLARATIONS} files declare dependencies; the rest were "
                                              "not read")
                break
            try:
                self.read_one(kind, path)
            except (ValueError, TypeError, AttributeError, RecursionError, MemoryError) as error:
                self.unread(path or ".", f"could not be read ({type(error).__name__})")

    def read_one(self, kind, path):
        if kind == "requirements":
            self.requirements_file(path)
        elif kind == "pyproject":
            self.pyproject_file(path)
        elif kind in ("setup.py", "setup.cfg"):
            found = self.setup_py(path) if kind == "setup.py" else read_setup_cfg(self.root, path)
            if found.get("ignored"):
                self.ignored.append(found["ignored"])
                return
            self.names |= found["names"]
            for file in sorted(found["files"]):
                self.queue.append(("requirements", file))
            if not found["names_complete"]:
                self.unread(posixpath.join(path, kind), "; ".join(found["names_why"]) or "not read in full")
        elif kind == "Pipfile":
            data = self.toml(path)
            if data is None:
                return
            for key, value in data.items():
                if key not in ("source", "requires", "scripts", "pipenv"):
                    self.table(value, f"{path} [{key}]", skip=())
        elif kind == "Pipfile.lock":
            text = self.text(path, MAX_LOCK)
            data = json.loads(text) if text is not None else None
            if text is not None and not isinstance(data, dict):
                self.unread(path, "could not be parsed")
            for key, value in (data or {}).items():
                if key != "_meta":
                    self.table(value, f"{path} {key}", skip=())
        elif kind in ("poetry.lock", "pdm.lock", "uv.lock"):
            # Every `name = "..."` in the file, package or dependency: lock files can be large, and a name too many
            # only costs a guess.
            for name in LOCKED_NAME.findall(self.text(path, MAX_LOCK) or ""):
                self.names.add(canonical(name))
        elif kind == "tox":
            # The dependencies of tox's test environments: names only, as for conda files (a line it cannot tell, or
            # a substitution, costs nothing: these environments are not what the code is checked in).
            config = configparser.ConfigParser(interpolation=None, strict=False)
            try:
                config.read_string(self.text(path) or "")
            except configparser.Error:
                return
            folder = path.rpartition("/")[0]
            for section in config.sections():
                for option in ("deps", "requires"):
                    for line in (config.get(section, option) if config.has_option(section, option) else "").splitlines():
                        line = re.sub(r"(^|\s)#.*", "", line).strip()
                        line = re.sub(r"^[\w.,!{}-]+:\s+", "", line)          # a factor condition: `py312: numpy`
                        if line.startswith(("-r", "-c")) and "{" not in line:
                            found = inside(self.root, posixpath.join(folder, line[2:].lstrip(" =")))
                            if found:
                                self.queue.append(("requirements", found))
                        elif line and not line.startswith("-") and "{" not in line:
                            name = requirement_name(line)
                            if name:
                                self.names.add(name)
        elif kind == "conda":
            # Conda's names are not always PyPI's; extra names only mean fewer guesses, so a line it cannot tell
            # costs nothing.
            for line in (self.text(path) or "").splitlines():
                match = re.match(r"^\s*-\s*([A-Za-z0-9][A-Za-z0-9._-]*)", line)
                if match and match.group(1).lower() not in ("pip", "python"):
                    self.names.add(canonical(match.group(1)))

    def requirements_file(self, path):
        text = self.text(path)
        if text is None:
            return
        folder = path.rpartition("/")[0]
        for raw in text.replace("\\\r\n", "").replace("\\\n", "").splitlines():
            line = re.sub(r"(^|\s)#.*", "", raw).strip()
            if not line or line.startswith("["):        # a section of an egg-info's requires.txt
                continue
            if line.startswith("-"):
                if line[:2] in ("-r", "-c", "-e") and not line.startswith("--"):
                    flag, value = line[:2], line[2:].lstrip(" =\t")
                else:
                    flag, value = re.match(r"(-[-\w]*)[=\s]*(.*)$", line).groups()
                if flag in ("-r", "--requirement", "-c", "--constraint"):
                    self.refer(folder, value.strip().strip("'\""), f"{path} {flag}")
                elif flag in ("-e", "--editable"):
                    self.local_or_named(folder, value, path)
                continue
            self.local_or_named(folder, re.split(r"\s+--?[A-Za-z]", line)[0].strip(), path)

    def local_or_named(self, folder, requirement, path):
        """A requirement that names a project, or a folder of the copy (whose own declarations are read where they
        sit); anything else (a URL without #egg=, a path outside the copy) leaves the declarations unread.  A local
        path is taken from the folder pip runs in, the root of the copy, not from the requirements file's folder:
        pip resolves `-e ./pkg` in requirements/dev.txt from where it runs."""
        name = requirement_name(requirement)
        if name is not None:
            self.names.add(name)
            return
        local = local_path(requirement)
        if local is not None and _inside_folder(self.root, local):
            return
        self.unread(path, f"{requirement[:80]} names no project the reader can tell, nor a folder inside the copy")

    def pyproject_file(self, path):
        data = self.toml(path)
        if data is None:
            return
        folder = path.rpartition("/")[0]
        tool = data.get("tool") if isinstance(data.get("tool"), dict) else {}
        build = data.get("build-system") if isinstance(data.get("build-system"), dict) else None
        project = data.get("project")
        if isinstance(project, dict):
            self.own(project.get("name"))
            if "dependencies" in project:
                self.strings(project["dependencies"], f"{path} [project] dependencies")
            optional = project.get("optional-dependencies")
            if isinstance(optional, dict):
                for extra, value in optional.items():
                    self.strings(value, f"{path} [project.optional-dependencies] {extra}")
            elif optional is not None:
                self.unread(path, "[project.optional-dependencies] is not a table")
            dynamic = project.get("dynamic") if isinstance(project.get("dynamic"), list) else []
            for field in ("dependencies", "optional-dependencies"):
                if field in dynamic:
                    self.dynamic(path, folder, field, tool, build)
        elif project is not None:
            self.unread(path, "[project] is not a table")
        groups = data.get("dependency-groups")
        if isinstance(groups, dict):
            for group, value in groups.items():
                self.strings(value, f"{path} [dependency-groups] {group}")
        if build is not None and "requires" in build:
            self.strings(build["requires"], f"{path} [build-system] requires")
        poetry = tool.get("poetry") if isinstance(tool.get("poetry"), dict) else None
        if poetry is not None:
            self.own(poetry.get("name"))
            self.table(poetry.get("dependencies"), f"{path} [tool.poetry.dependencies]")
            self.table(poetry.get("dev-dependencies"), f"{path} [tool.poetry.dev-dependencies]")
            group = poetry.get("group")
            for name, value in (group.items() if isinstance(group, dict) else ()):
                self.table(value.get("dependencies") if isinstance(value, dict) else value,
                           f"{path} [tool.poetry.group.{name}.dependencies]")
        pdm = tool.get("pdm") if isinstance(tool.get("pdm"), dict) else {}
        for key in ("dev-dependencies",):
            if isinstance(pdm.get(key), dict):
                for group, value in pdm[key].items():
                    self.strings(value, f"{path} [tool.pdm.{key}] {group}")
        uv = tool.get("uv") if isinstance(tool.get("uv"), dict) else {}
        for key in ("dev-dependencies", "constraint-dependencies", "override-dependencies"):
            if key in uv:
                self.strings(uv[key], f"{path} [tool.uv] {key}")
        if isinstance(uv.get("sources"), dict):
            self.table(uv["sources"], f"{path} [tool.uv.sources]", skip=())
        flit = tool.get("flit") if isinstance(tool.get("flit"), dict) else {}
        metadata = flit.get("metadata") if isinstance(flit.get("metadata"), dict) else None
        if metadata is not None:
            self.own(metadata.get("dist-name") or metadata.get("module"))
            for key in ("requires", "dev-requires"):
                if key in metadata:
                    self.strings(metadata[key], f"{path} [tool.flit.metadata] {key}")
            extras = metadata.get("requires-extra")
            for extra, value in (extras.items() if isinstance(extras, dict) else ()):
                self.strings(value, f"{path} [tool.flit.metadata.requires-extra] {extra}")
        hatch = tool.get("hatch") if isinstance(tool.get("hatch"), dict) else {}
        envs = hatch.get("envs") if isinstance(hatch.get("envs"), dict) else {}
        for name, value in envs.items():
            for key in ("dependencies", "extra-dependencies"):
                if isinstance(value, dict) and key in value:
                    self.strings(value[key], f"{path} [tool.hatch.envs.{name}] {key}")
        if build is not None and not isinstance(project, dict) and poetry is None and metadata is None \
                and not self.builds(folder):
            self.unread(path, "declares a build but no dependency list the reader follows")

    def dynamic(self, path, folder, field, tool, build):
        """Dependencies that pyproject.toml leaves to the build: the files [tool.setuptools.dynamic] (or Hatch's
        requirements_txt hook) names, or setup.py and setup.cfg, which are read where they sit."""
        where = f"{path} dynamic {field}"
        setuptools = tool.get("setuptools") if isinstance(tool.get("setuptools"), dict) else {}
        listed = setuptools.get("dynamic") if isinstance(setuptools.get("dynamic"), dict) else {}
        entry = listed.get(field)
        specs = [entry] if field == "dependencies" else list(entry.values()) if isinstance(entry, dict) else []
        files = [spec.get("file") for spec in specs if isinstance(spec, dict) and "file" in spec]
        if specs and len(files) == len(specs):
            for value in files:
                for name in ([value] if isinstance(value, str) else value if isinstance(value, list) else [None]):
                    self.refer(folder, name, where)
            return
        backend = build.get("build-backend") if isinstance(build, dict) else None
        if backend in (None, "setuptools.build_meta", "setuptools.build_meta:__legacy__") and self.builds(folder):
            return   # setuptools takes them from setup.py or setup.cfg, read where they sit
        hatch = tool.get("hatch") if isinstance(tool.get("hatch"), dict) else {}
        metadata = hatch.get("metadata") if isinstance(hatch.get("metadata"), dict) else {}
        hooks = metadata.get("hooks") if isinstance(metadata.get("hooks"), dict) else {}
        requirements_txt = hooks.get("requirements_txt")
        if field == "dependencies" and isinstance(requirements_txt, dict) and isinstance(requirements_txt.get("files"), list):
            for name in requirements_txt["files"]:
                self.refer(folder, name, where)
            return
        self.unread(where, "the build works them out, and the reader does not see from where")


def declared_names(root, copy=None):
    """Every project the repository at `root` declares as a dependency in a file the structured reader knows, for
    `guess` to leave alone: {"names": canonical names, "complete": whether every declaration was read in full,
    "notes": [what could not be read, and why], "ignored": [setup.py files that are no packaging script]}.  Read,
    never run: requirements and constraints files (a .txt, .in or .pip file named for requirements or constraints
    or kept in a requirements/ folder, and every file that one of these, setup.py, setup.cfg or pyproject.toml
    names, -r and -c included), pyproject.toml (the project's dependencies and extras, dependency groups, the build
    system's requirements, and the dependency tables of Poetry, PDM, uv, Flit and Hatch), setup.py and setup.cfg
    (install_requires, extras_require, tests_require, setup_requires), Pipfile, Pipfile.lock, poetry.lock,
    pdm.lock, uv.lock, tox.ini and conda environment files, in every folder of the copy outside environment
    folders; the project's own name counts too.  A name is a name whatever its version, extras or marker.  Pins in
    any other file are for `scan` to find."""
    found = _Declarations(root, _Copy(root) if copy is None else copy)
    found.read_all()
    return {"names": found.names, "complete": found.complete, "notes": found.notes, "ignored": found.ignored}


def _lines_with(hint, text, after=0):
    """Each line of `text` in which `hint` matches, once, with the `after` characters that follow it, and where the
    line starts in that: a pattern that matches only within a line holding `hint` gives there what it gives in the
    whole text, and finding those lines first (one quick pass) is much faster than trying it at every position."""
    position = 0
    while True:
        found = hint.search(text, position)
        if found is None:
            return
        start = text.rfind("\n", 0, found.start()) + 1
        end = text.find("\n", found.end())
        end = len(text) if end < 0 else end
        yield text[start:end + after], end - start
        position = end + 1


def _scan_text(path, text, out):
    """The projects that `text` (of the file `path`) names with a version, into out["names"]; for Python code, the
    modules that a probe call names as a string, into out["probed"], and the names assigned from a probe call,
    into out["probe_names"].  Each pattern is matched only on the lines that hold its hint (`_lines_with`), which
    gives what matching it on the whole text gives."""
    lower = path.lower()
    name = lower.rpartition("/")[2]
    found = out["names"]
    for pattern, hint in ((PIN, PIN_HINT), (DIRECT, DIRECT_HINT), (WHEEL_FILE, WHEEL_HINT)):
        for line, _ in _lines_with(hint, text):
            found.update(canonical(match.group(1)) for match in pattern.finditer(line))
    if "egg=" in text:
        found.update(canonical(match.group(1)) for match in EGG.finditer(text))
    for line, _ in _lines_with(CONDA_HINT, text):
        for command in CONDA_INSTALL.findall(line):
            found.update(canonical(match.group(1)) for match in CONDA_PIN.finditer(command))
    if lower.endswith(".toml") or name in ("pipfile",):
        found.update(canonical(match.group(1)) for match in PIN_TABLE.finditer(text))
    if lower.endswith((".yml", ".yaml")):
        found.update(canonical(match.group(1)) for match in PIN_ITEM.finditer(text))
    if lower.endswith(".txt"):
        found.update(canonical(match.group(1)) for match in CONDA_LINE.finditer(text))
    if lower.endswith((".py", ".pyw")):
        # A probe call starts on a line that names a probe, and its argument can follow on the next lines.
        for window, length in _lines_with(PROBE_HINT, text, after=400):
            out["probed"].update(match.group(2) for match in PROBE_CALL.finditer(window) if match.start() < length)
            out["probe_names"].update(match.group(1) for match in PROBE_ASSIGNMENT.finditer(window)
                                      if match.start() < length)


def scan(copy):
    """The text scan: every text file of the copy (environment folders left out, _Copy), read as text up to
    MAX_SCAN_BYTES each, for the projects it names with a version (`_scan_text`: requirement-shaped tokens with a
    version operator anywhere, `name @ url`, `#egg=name`, wheel file names, conda pins, TOML entries and YAML list
    items with a version) and, in Python code, for probes (PROBE_CALL, PROBE_ASSIGNMENT).  Returns {"names":
    canonical names, "probed": module or project names that a probe call gives as a string, "probe_names": names
    assigned from a probe call, "files": how many files were read, "too_large": how many text files were larger
    than MAX_SCAN_BYTES and not read, "complete": whether every text file was read, "why": why not}.  Files with a
    binary ending (BINARY_SUFFIXES), with a NUL byte near their start, or that are links leading outside the copy
    are not text for it; more than MAX_SCAN_FILES text files, or more than SCAN_SECONDS, and the scan is not
    complete."""
    out = {"names": set(), "probed": set(), "probe_names": set(), "files": 0, "too_large": 0, "complete": True,
           "why": None}
    started, seen = time.monotonic(), set()
    for path in sorted(copy.all):
        _tick()
        if path.lower().endswith(BINARY_SUFFIXES):
            continue
        found = inside(copy.root, path)
        if found is None or found in seen:
            continue    # a link that leads outside the copy, a device, or a file already read through a link
        seen.add(found)
        if out["files"] >= MAX_SCAN_FILES:
            out.update(complete=False, why=f"the copy has more than {MAX_SCAN_FILES} text files, and the scan for "
                                           "pinned requirements read only that many")
            break
        if time.monotonic() - started > SCAN_SECONDS:
            out.update(complete=False, why=f"the scan for pinned requirements took longer than {SCAN_SECONDS} s")
            break
        try:
            full = os.path.join(copy.root, found)
            if os.path.getsize(full) > MAX_SCAN_BYTES:
                out["too_large"] += 1
                continue
            with open(full, "rb") as handle:
                data = handle.read(MAX_SCAN_BYTES + 1)
        except OSError as error:
            out.update(complete=False, why=f"{path[:120]} could not be read for the scan ({type(error).__name__})")
            break
        if not data.startswith((b"\xff\xfe", b"\xfe\xff")) and b"\0" in data[:8192]:
            continue
        out["files"] += 1
        _scan_text(path, _decode(data), out)
    return out


def probe_names(tree, known=frozenset()):
    """The names that a module assigns from a probe (`HAS_X = find_spec("x") is not None`, `spec = find_spec("x")`,
    `ok = is_x_available()`, or from a name already known as one), with `known` (from `scan`): an import under an
    `if` that tests one of them is optional (`imports`)."""
    names = set(known)
    assignments = [node for node in ast.walk(tree) if isinstance(node, (ast.Assign, ast.AnnAssign, ast.NamedExpr))
                   and node.value is not None]
    for _ in range(3):   # a name assigned from another probe name, a few steps deep
        before = len(names)
        for node in assignments:
            if _probes(node.value, names):
                for target in (node.targets if isinstance(node, ast.Assign) else [node.target]):
                    for part in ast.walk(target):
                        if isinstance(part, ast.Name):
                            names.add(part.id)
                        elif isinstance(part, ast.Attribute):
                            names.add(part.attr)
        if len(names) == before:
            break
    return names


def probed_projects(probed, top=None):
    """The canonical project names that the strings of probe calls (`scan`'s "probed": module names, or project
    names for importlib.metadata) stand for: each string itself, and the distribution its module maps to."""
    out = set()
    for text in probed:
        text = text.strip(".")
        if not text:
            continue
        out.add(canonical(text))
        if all(part.isidentifier() for part in text.split(".")):
            project, _ = distribution(text, top)
            if project:
                out.add(canonical(project))
    return out


# --- what the code imports and nobody declared -----------------------------------------------------------------

class _Copy(Tree):
    """A copy of the project's files on disk: every file under `root`, environment folders (ENVIRONMENT_DIRS, and
    any folder that holds a pyvenv.cfg) left out; "dirs" are its folders, links to folders included (never
    followed)."""

    def __init__(self, root):
        self.root = root
        self.all, self.dirs = set(), set()
        for directory, dirs, names in os.walk(root):
            _tick()
            relative = os.path.relpath(directory, root).replace(os.sep, "/")
            prefix = "" if relative == "." else relative + "/"
            kept = []
            for name in dirs:
                if name in ENVIRONMENT_DIRS or os.path.isfile(os.path.join(directory, name, "pyvenv.cfg")):
                    continue
                self.dirs.add(prefix + name)
                kept.append(name)
            dirs[:] = kept
            for name in names:
                self.all.add(prefix + name)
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


def _catches_import_errors(handler):
    """Whether an except clause catches a failed import: a bare except, or one that names ImportError,
    ModuleNotFoundError, Exception or BaseException."""
    if handler.type is None:
        return True
    types = handler.type.elts if isinstance(handler.type, ast.Tuple) else [handler.type]
    return any((dotted(kind) or "").rpartition(".")[2] in IMPORT_ERRORS for kind in types)


def _suppresses_import_errors(expression):
    """Whether a with item is contextlib.suppress() of a failed import."""
    return isinstance(expression, ast.Call) and (dotted(expression.func) or "").rpartition(".")[2] == "suppress" and \
        any((dotted(argument) or "").rpartition(".")[2] in IMPORT_ERRORS for argument in expression.args)


def _called(node):
    """The last name of what a call calls (`find_spec` for importlib.util.find_spec(...)), or ""."""
    func = node.func
    return func.attr if isinstance(func, ast.Attribute) else func.id if isinstance(func, ast.Name) else ""


def _probes(test, names=frozenset()):
    """Whether an expression asks whether a module can be imported or is installed: a probe call (PROBES, or a call
    whose name holds "available", such as is_torch_available()), `sys.modules`, or a name in `names` (names assigned
    from a probe, probe_names)."""
    for node in ast.walk(test):
        if isinstance(node, ast.Call):
            called = _called(node)
            if called in PROBES or "available" in called.lower():
                return True
        elif isinstance(node, ast.Attribute):
            if node.attr in names or dotted(node) == "sys.modules":
                return True
        elif isinstance(node, ast.Name) and node.id in names:
            return True
    return False


def imports(tree, probe_names=frozenset()):
    """(module, [submodule candidates], ImportFrom node of a relative import or None, optional) for every import in a
    module, those under `if TYPE_CHECKING:` left out; `importlib.import_module("name")` counts as an import.  An
    import is optional, the code running on without it by design, when it sits in a `try:` block (or its `else:`)
    whose handlers catch a failed import (_catches_import_errors), in such a handler, under `with suppress(ImportError)`,
    or under an `if` whose test probes for a module or names a variable assigned from a probe (_probes, with
    `probe_names`)."""
    out = []

    def visit(node, optional):
        for child in ast.iter_child_nodes(node):
            if isinstance(child, ast.If) and _type_checking(child.test):
                for statement in child.orelse:
                    visit_one(statement, optional)
            elif isinstance(child, (ast.Try, getattr(ast, "TryStar", ast.Try))):
                guarded = optional or any(_catches_import_errors(handler) for handler in child.handlers)
                for statement in child.body:
                    visit_one(statement, guarded)
                for handler in child.handlers:
                    visit_one(handler, optional or _catches_import_errors(handler))
                for statement in child.orelse:
                    visit_one(statement, guarded)
                for statement in child.finalbody:
                    visit_one(statement, optional)
            elif isinstance(child, (ast.With, ast.AsyncWith)) and \
                    any(_suppresses_import_errors(item.context_expr) for item in child.items):
                for statement in child.body:
                    visit_one(statement, True)
            elif isinstance(child, ast.If) and _probes(child.test, probe_names):
                visit_one(child.test, optional)
                for statement in child.body + child.orelse:
                    visit_one(statement, True)
            else:
                visit_one(child, optional)

    def visit_one(child, optional):
        if isinstance(child, ast.Import):
            out.extend((alias.name, [], None, optional) for alias in child.names)
        elif isinstance(child, ast.ImportFrom):
            names = [alias.name for alias in child.names if alias.name != "*"]
            if child.level:
                out.append((child.module or "", names, child, optional))
            elif child.module:
                out.append((child.module, [f"{child.module}.{name}" for name in names], None, optional))
        else:
            name = dynamic_import(child)
            if name:
                out.append((name, [], None, optional))
        visit(child, optional)

    visit(tree, False)
    return out


def local_names(copy):
    """Every name the project's own code could be imported by: the name of every folder and the stem of every
    module file (MODULE_SUFFIXES: sources, stubs, Cython, compiled modules and the sources of extension modules)
    anywhere in the copy, environment folders left out (_Copy).  A namespace package below any folder, a script
    that imports its neighbour by bare name and a module built at install time all count; a name too many only
    costs a guess."""
    names = {path.rpartition("/")[2] for path in copy.dirs}
    for path in copy.all:
        name = path.rpartition("/")[2]
        if name.lower().endswith(MODULE_SUFFIXES):
            names.add(name.split(".")[0])
    return {name for name in names if name.isidentifier()}


def distribution(module, top=None):
    """(distribution, the module path it provides) for an imported module (dotted name), or (None, None): for a bare
    namespace, and for a module whose same-name project is not the module (NOT_THE_MODULE)."""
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
    if parts[0] in DISTRIBUTIONS:
        return DISTRIBUTIONS[parts[0]], parts[0]
    if canonical(parts[0]) in NOT_THE_MODULE:
        return None, None
    return parts[0], parts[0]


def declared_as(project, module, declared):
    """The name in `declared` (canonical names the repository declares) that may stand for `project`, the
    distribution a guess maps `module` to, or None: the same project; another that provides the module
    (ALTERNATIVES); one with the module's name as a part of its own (tensorflow-cpu for tensorflow, the `azure`
    bundle for azure.storage.blob; for a namespace such as azure.* or google.*, only the bundle of that name); one
    whose name is all in the project's (azure-storage for azure-storage-blob, google-cloud for google-cloud-storage).
    Erring on the side of a match costs only a guess."""
    project = canonical(project)
    if project in declared:
        return project
    first = module.split(".")[0]
    tokens = set(project.split("-"))
    namespace = any(space.split(".")[0] == first for space in NAMESPACES)
    for name in sorted(declared):
        parts = name.split("-")
        if name in ALTERNATIVES.get(first, ()) or (len(parts) > 1 and set(parts) <= tokens) \
                or (canonical(first) in parts and (not namespace or name == canonical(first))):
            return name
    return None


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


def infer(root, paths, present_in=(), top=None, limit=MAX_FILES, declared=frozenset(), copy=None, probes=None):
    """What to install for imports nobody declared, from the files of the copy at `root` (see the module docstring).
    `paths`: the changed Python files; `present_in`: folders whose modules count as installed; `declared`: canonical
    names of projects the repository declares, never kept (declared_as); `probes`: `scan`'s record (made here when
    not given), whose probed modules are optional wherever they are imported.  Returns a record whose
    "requirements" are the distributions to install, those imported nearest the changed files first, whose "direct"
    are those of them that the changed files import themselves, and whose "modules" maps the module each provides
    to it.  A file that cannot be parsed (a syntax error, or nesting too deep for the parser) is skipped and
    counted, nothing else."""
    top = top_projects() if top is None else top
    record = {"files": 0, "requirements": [], "direct": [], "modules": {}}
    copy = _Copy(root) if copy is None else copy
    origins = [path for path in dict.fromkeys(paths) if path in copy.py]
    if not origins:
        return record
    probes = scan(copy) if probes is None else probes
    probed = probed_projects(probes["probed"], top)
    resolver = Resolver(copy, "-.py")   # a name no file has: each file is placed (and parsed) below, guarded
    queue = deque((path, 0) for path in origins)
    queued = set(origins)
    imported, optional = {}, set()

    def find(name, roots):
        resolver.roots = roots
        return resolver.find(name)

    while queue and record["files"] < limit:
        _tick()
        path, depth = queue.popleft()
        record["files"] += 1
        try:
            tree = ast.parse(copy.read(path) or "")
            found = imports(tree, probe_names(tree, probes["probe_names"]))
            base, module = resolver.place(path)
        except (SyntaxError, ValueError, RecursionError, MemoryError):
            record["files_not_parsed"] = record.get("files_not_parsed", 0) + 1
            continue
        roots = [r for r in dict.fromkeys([base, "", "src", "lib", "python"]) if r == "" or r in resolver.dirs]
        is_package = path.endswith("__init__.py")
        follow = []
        for name, also, relative, guarded in found:
            if guarded:
                # Optional by design: neither installed nor followed (what a module imported this way imports is
                # optional too), and so is every other import of it (`if HAS_NUMBA: import numba.cuda`).
                top_name = name.split(".")[0]
                if relative is None and top_name not in STDLIB and not find(top_name, roots):
                    optional.add(top_name)
                continue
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
    local = local_names(copy)
    declared = {canonical(name) for name in declared}
    kept, mapped, unmapped, refused, probed_here = {}, set(), set(), set(), set()
    notes = {"local": set(), "private": set(), "usually_local": set(), "already_installed": set(), "declared": set(),
             "not_in_top_list": set()}
    for name, depth in sorted(imported.items(), key=lambda item: (item[1], item[0])):
        first = name.split(".")[0]
        if first in local:
            notes["local"].add(first)
            continue
        if first in optional:
            continue
        if first.startswith("_"):
            notes["private"].add(first)
            continue
        if first in USUALLY_LOCAL:
            notes["usually_local"].add(first)
            continue
        project, provides = distribution(name, top)
        if project is None:
            (refused if canonical(first) in NOT_THE_MODULE else unmapped).add(name)
            continue
        mapped.add(name)
        if canonical(project) in probed or canonical(provides) in probed:
            # A probe call somewhere in the repository names it: the code runs without it by design.
            probed_here.add(provides)
            continue
        if present(provides, present_in):
            notes["already_installed"].add(provides)
        elif declared_as(project, provides, declared):
            notes["declared"].add(canonical(project))
        elif canonical(project) not in top:
            notes["not_in_top_list"].add(f"{provides} ({project})" if canonical(project) != canonical(provides) else provides)
        else:
            kept.setdefault(canonical(project), (depth, provides))

    def unexplained(names):
        # A namespace (`google`, `azure`) names no project of its own; it is worth a note only when nothing under it
        # did.
        return {name for name in names if not any(other.startswith(name + ".") for other in mapped)
                and not any(name.startswith(other + ".") for other in names)}

    notes["no_distribution"] = unexplained(unmapped)
    notes["never_guessed"] = unexplained(refused)
    notes["optional"] = (optional - local) | probed_here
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


def guess(root, paths, present_in=(), top=None, limit=MAX_FILES, also_declared=(), seconds=GUESS_SECONDS):
    """What to install on a guess for the changed files `paths` of the copy at `root`.  The runner and the Action
    both call this, so that they guess alike: `infer`, with every project that the repository declares anywhere
    left out whatever its version or marker, and whether or not its own install worked (declared_names, the
    structured reader, and `scan`, which finds pins in every other text file), and so is every name in
    `also_declared` (what the runner's declared projects that did not install would have brought in,
    declared_dependencies): such a project is never named here.  pip can still bring one in as a requirement of
    a guessed package; it is then among what the guess installed (provided_modules), so it counts as guessed.  When a
    declaration could not be read in full, when the scan could not read every text file, or when all this takes
    longer than `seconds`, nothing is guessed: the record's "status" is "skipped", its "reason" says why, and
    "not_guessed" lists what would have been guessed (when that is known).  "declarations_ignored" lists the
    setup.py files that are no packaging script."""
    token = _DEADLINE.set(time.monotonic() + seconds)
    try:
        return _guess(root, paths, present_in, top, limit, also_declared)
    except TimeUp:
        return {"files": 0, "requirements": [], "direct": [], "modules": {}, "status": "skipped",
                "reason": f"the guess took longer than {seconds:g} s and was given up, so nothing was guessed"}
    finally:
        _DEADLINE.reset(token)


def _guess(root, paths, present_in, top, limit, also_declared):
    copy = _Copy(root)
    names = declared_names(root, copy)
    found = scan(copy)
    declared = names["names"] | found["names"] | {canonical(name) for name in also_declared}
    record = infer(root, paths, present_in=present_in, top=top, limit=limit, declared=declared, copy=copy,
                   probes=found)
    record["text_files_scanned"] = found["files"]
    if names["notes"]:
        record["declarations_not_read"] = names["notes"][:10]
    if names["ignored"]:
        record["declarations_ignored"] = names["ignored"][:10]
    if not names["complete"]:
        skip(record, f"the repository declares dependencies in a form the reader could not read in full without "
                     f"running its build ({names['notes'][0] if names['notes'] else 'see declarations_not_read'}), "
                     "and a guess could bring in another version of one of them")
    elif not found["complete"]:
        skip(record, f"{found['why']}, and a guess could bring in another version of a project pinned in a file it "
                     "did not read")
    return record


# --- what the declared projects that did not install would have brought in ----------------------------------------

METADATA_INDEX = "https://pypi.org/pypi"   # PyPI's JSON API; tests point it at a folder of files (file://)
METADATA_SECONDS = 120                     # for all the fetches of one pull request together
MAX_METADATA = 64_000_000                  # bytes of one fetched document


def declared_install(root, found):
    """The projects that the declared install (declared(root) is `found`) asks for, read the way pip would take
    them: {"projects": [(canonical name, the requirement as written)], "unknown": [lines that name no project and
    no folder of the copy], "complete": whether every declared requirement was read}.  Requirements
    files are followed through -r inside the copy; a local project (`-e .`, `./pkg`, taken from the root as pip
    does) counts with what its own build declares (declared with requirement_files false); options count for
    nothing (a constraints file adds no project).  Markers are kept: `needed` judges them."""
    out = {"projects": [], "unknown": [], "complete": bool(found["complete"])}
    seen_files, seen_folders = set(), set()

    def requirement(text, where):
        name = requirement_name(text)
        if name is not None:
            out["projects"].append((name, text))
            return
        local = local_path(text)
        if local is not None and _inside_folder(root, local):
            folder = os.path.relpath(os.path.realpath(os.path.join(root, local)), os.path.realpath(root))
            folder = "" if folder == "." else folder.replace(os.sep, "/")
            if folder in seen_folders:
                return
            seen_folders.add(folder)
            own = declared(os.path.join(root, folder), requirement_files=False) if folder else \
                declared(root, requirement_files=False)
            out["complete"] = out["complete"] and own["complete"]
            for kind, value in own["items"]:
                if kind == "req":
                    requirement(value, f"{folder or '.'} (a local project)")
                else:
                    requirements_file(posixpath.join(folder, value) if folder else value)
            return
        out["unknown"].append(f"{where}: {text[:80]}")
        out["complete"] = False

    def requirements_file(path):
        found_path = inside(root, path)
        if found_path is None:
            out["unknown"].append(f"{path[:80]}: not a file inside the copy")
            out["complete"] = False
            return
        if found_path in seen_files:
            return
        seen_files.add(found_path)
        try:
            with open(os.path.join(root, found_path), "rb") as handle:
                data = handle.read(MAX_SOURCE + 1)
        except OSError:
            data = b"x" * (MAX_SOURCE + 1)
        if len(data) > MAX_SOURCE:
            out["unknown"].append(f"{path[:80]}: could not be read")
            out["complete"] = False
            return
        folder = found_path.rpartition("/")[0]
        for raw in _decode(data).replace("\\\r\n", "").replace("\\\n", "").splitlines():
            line = re.sub(r"(^|\s)#.*", "", raw).strip()
            if not line:
                continue
            if line.startswith("-"):
                if line[:2] in ("-r", "-c", "-e") and not line.startswith("--"):
                    flag, value = line[:2], line[2:].lstrip(" =\t")
                else:
                    flag, value = re.match(r"(-[-\w]*)[=\s]*(.*)$", line).groups()
                value = value.strip().strip("'\"")
                if flag in ("-r", "--requirement"):
                    requirements_file(posixpath.join(folder, value) if folder else value)
                elif flag in ("-e", "--editable"):
                    requirement(value, path)
                continue
            requirement(re.split(r"\s+--?[A-Za-z]", line)[0].strip(), path)

    for kind, value in found["items"]:
        (requirement(value, found["source"] or "the project") if kind == "req" else requirements_file(value))
    return out


def needed(text, extras=()):
    """(canonical name, the version it pins with ==, or None; its extras) for a requirement whose marker holds for
    this Python (with one of `extras`, those asked of the project that requires it, or none), else None (a
    requirement packaging cannot parse counts, by its name, with no version)."""
    try:
        parsed = requirement_class()[0](text)
    except Exception:   # packaging refuses it, or cannot be imported
        name = requirement_name(text)
        return (name, None, ()) if name else None
    if parsed.marker is not None:
        try:
            if not any(parsed.marker.evaluate({"extra": extra}) for extra in ("", *extras)):
                return None
        except Exception:
            pass   # a marker that cannot be judged counts as one that holds
    specifiers = list(parsed.specifier)
    pinned = specifiers[0].version if len(specifiers) == 1 and specifiers[0].operator in ("==", "===") \
        and "*" not in specifiers[0].version else None
    return canonical(parsed.name), pinned, tuple(sorted(parsed.extras))


def requires_dist(entries, extras=()):
    """The requirements (strings) of a release's metadata entries ("requires_dist") that apply to this Python
    with the extras `extras`."""
    out = []
    for entry in entries or ():
        if not isinstance(entry, str):
            continue
        try:
            parsed = requirement_class()[0](entry)
        except Exception:   # packaging refuses it, or cannot be imported
            name = requirement_name(entry)
            if name:
                out.append(name)
            continue
        if parsed.marker is not None:
            try:
                if not any(parsed.marker.evaluate({"extra": extra}) for extra in ("", *extras)):
                    continue
            except Exception:
                pass
        out.append(entry)
    return out


def tls_context(url):
    """The TLS settings for fetching `url` as pip would: the certificate file that the environment names for pip
    (PIP_CERT, SSL_CERT_FILE, REQUESTS_CA_BUNDLE; a proxy that inspects TLS needs one), else the system's.  None for
    a URL that is not https."""
    if not url.startswith("https:"):
        return None
    import ssl
    cafile = next((os.environ[n] for n in ("PIP_CERT", "SSL_CERT_FILE", "REQUESTS_CA_BUNDLE")
                   if os.environ.get(n) and os.path.isfile(os.environ[n])), None)
    return ssl.create_default_context(cafile=cafile)


def fetch_requires(name, version=None, index=None, timeout=30):
    """A release's "requires_dist" from the package index's JSON API (`index`, METADATA_INDEX by default): the
    release `version`, or the newest when it is None.  Raises OSError (or ValueError) when it cannot be had."""
    import urllib.request
    index = (index or METADATA_INDEX).rstrip("/")
    url = f"{index}/{name}/{version}/json" if version else f"{index}/{name}/json"
    request = urllib.request.Request(url, headers={"Accept": "application/json", "User-Agent": "claim-check"})
    with urllib.request.urlopen(request, timeout=timeout, context=tls_context(url)) as response:
        data = response.read(MAX_METADATA + 1)
    if len(data) > MAX_METADATA:
        raise ValueError("the metadata is larger than the reader reads")
    info = json.loads(data.decode("utf-8")).get("info")
    if not isinstance(info, dict):
        raise ValueError("the metadata has no info")
    entries = info.get("requires_dist") or []
    if not isinstance(entries, list):
        raise ValueError("requires_dist is not a list")
    return entries


def declared_dependencies(projects, installed, fetch=fetch_requires, limit=METADATA_FETCHES,
                          seconds=METADATA_SECONDS):
    """What the declared projects that did not install (`projects`: [(canonical name, pinned version or None,
    extras)]) would have brought in, from the package index's metadata (`fetch(name, version)` -> requires_dist),
    two levels deep: their own requirements, and the requirements of those of them that are not installed either
    (`installed`: canonical names), each with its marker judged for this Python.  Returns {"names": canonical
    names, "projects": the projects asked about, "fetches": how many were made, "complete": whether every fetch
    needed worked within `limit` fetches and `seconds`, "why": why not}.  A caller that cannot have them all must
    guess nothing: a guess could bring in another version of one of them."""
    started = time.monotonic()
    out = {"names": set(), "projects": sorted({name for name, _, _ in projects}), "fetches": 0, "complete": True,
           "why": None}
    asked = set()

    def ask(name, version, extras):
        if (name, version, extras) in asked:
            return []
        asked.add((name, version, extras))
        if out["fetches"] >= limit:
            raise LookupError(f"they need more than {limit} metadata fetches")
        if time.monotonic() - started > seconds:
            raise LookupError(f"the metadata fetches took longer than {seconds} s")
        out["fetches"] += 1
        try:
            entries = fetch(name, version)
        except Exception as error:   # the network, a missing release, a page that is not the JSON expected
            what = f"{name}=={version}" if version else name
            raise LookupError(f"the metadata of {what} could not be fetched ({scrub(str(error))[:120] or type(error).__name__})")
        return requires_dist(entries, extras)

    try:
        second = []
        for name, version, extras in sorted(set(projects)):
            for entry in ask(name, version, extras):
                wanted = needed(entry, extras)
                if wanted is None:
                    continue
                out["names"].add(wanted[0])
                if wanted[0] not in installed:
                    second.append(wanted)
        for name, version, extras in sorted(set(second)):
            for entry in ask(name, version, extras):
                wanted = needed(entry, extras)
                if wanted is not None:
                    out["names"].add(wanted[0])
    except LookupError as error:
        out.update(complete=False, why=str(error))
    return out


def installed_projects(folders):
    """The canonical names of the distributions installed in `folders` (their .dist-info and .egg-info folders)."""
    out = set()
    for folder in folders:
        try:
            entries = os.listdir(folder)
        except OSError:
            continue
        for entry in entries:
            for suffix in (".dist-info", ".egg-info"):
                if entry.endswith(suffix):
                    out.add(canonical(entry[:-len(suffix)].split("-")[0]))
    return out


def provided_modules(folder, before=()):
    """{canonical project: [the top-level modules it provides]} for every distribution installed in `folder` whose
    .dist-info is not in `before` (folder names): read from its top_level.txt, else from the module files its
    RECORD lists.  What a guess installed, for whoever must know which modules came from a guess."""
    out = {}
    try:
        listed = sorted(os.listdir(folder))
    except OSError:
        return out
    for entry in listed:
        if not entry.endswith(".dist-info") or entry in before:
            continue
        project = canonical(entry[:-len(".dist-info")].rsplit("-", 1)[0])
        modules = set()
        for name in ("top_level.txt", "RECORD"):
            try:
                with open(os.path.join(folder, entry, name), encoding="utf-8", errors="replace") as handle:
                    text = handle.read(MAX_SOURCE)
            except OSError:
                continue
            for line in text.splitlines():
                path = line.split(",")[0].strip().replace("\\", "/")
                if name == "top_level.txt":
                    modules.add(path.split("/")[0])
                elif path.endswith((".py", ".so", ".pyd", ".pyi")) and not path.startswith(("../", "/")):
                    first = path.split("/")[0]
                    modules.add(first if "/" in path else first.split(".")[0])
            if modules:
                break
        out[project] = sorted(module for module in modules if module.isidentifier())
    return out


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


# PyTorch's index of builds for the CPU alone, which the installs give pip as an extra index (TorchIndex).  torch
# from PyPI is the build for GPUs on Linux x86_64: torch 2.16.0 for Python 3.13 and the CUDA libraries it
# requires came to 29 wheels and 3.1 GB, and such an install filled 18 GB of disk with pip's cache and temporary
# folders in one of the study's runs.  From this index torch 2.16.0 is one wheel of 223 MB.  "pypi" adds no index.
# Tests point "cpu" at a local server.
TORCH_INDEXES = {"cpu": "https://download.pytorch.org/whl/cpu", "pypi": None}
PROBE_SECONDS = 10           # how long the check that the index answers waits for each of its two requests


def reads_no_index(options=(), environment=None):
    """Whether pip, given the command-line `options` and `environment` (os.environ by default), reads no package
    index at all (--no-index, or PIP_NO_INDEX set to a value pip takes for true).  Such a pip ignores every index,
    an extra one included: with pip 24.0 and 26.2.2, no request reached a local server given as the extra index."""
    if "--no-index" in options:
        return True
    value = (os.environ if environment is None else environment).get("PIP_NO_INDEX", "")
    return value.strip().lower() in ("1", "y", "yes", "t", "true", "on")


def index_answers(url, timeout=PROBE_SECONDS):
    """"" when pip can use the package index at `url`, else why not.  The index's page for torch is fetched, with
    the environment's proxy and certificate settings as pip takes them, then the root of the server that its first
    link points to (PyTorch keeps the wheels on another host than the pages).  Any answer below 500 counts: pip asks
    once for a page that answers 403 or 404 (as PyTorch's index answers for a project it does not have) and goes on.
    No answer (a refused or timed-out connection, a proxy that refuses the host, a failed TLS handshake) or a 5xx
    answer does not count, for pip would then ask for every project's page there six times, with growing pauses
    between (about 8 seconds a project: 46 seconds for six projects, against 1 second without the extra index),
    before it went on without it."""
    import http.client
    import urllib.error
    import urllib.parse
    import urllib.request

    def get(address):
        request = urllib.request.Request(address, headers={"User-Agent": "claim-check"})
        try:
            with urllib.request.urlopen(request, timeout=timeout, context=tls_context(address)) as response:
                return response.read(65536)
        except urllib.error.HTTPError as error:
            if error.code >= 500:
                raise
            return b""

    try:
        page = get(url.rstrip("/") + "/torch/")
        link = re.search(rb'href="(https?://[^"/?#]+)', page)
        files = link.group(1).decode("ascii", "replace") if link else ""
        if files and urllib.parse.urlsplit(files).netloc != urllib.parse.urlsplit(url).netloc:
            get(files + "/")
    except (OSError, ValueError, http.client.HTTPException) as error:   # URLError, HTTPError and timeouts are OSErrors
        return scrub(f"{type(error).__name__}: {error}")[:200]
    return ""


TORCH_PROJECTS = frozenset({"torch", "torchvision", "torchaudio"})   # what PyTorch's index is given for
_REQUIREMENT_FILE = re.compile(r"(-r|--requirement)(?:[ =]\s*|(?=[^-\s]))?(\S*)")
_INDEX_OPTION = re.compile(r"(-i|--index-url|--extra-index-url)(?![\w-])")
# A requirement on torch, torchvision or torchaudio as a project's build files write one (a quoted string).
_TORCH_IN_FILE = re.compile(r"""["']\s*(torch|torchvision|torchaudio)\s*(?:[<>=!~;\[,@ ]|["'])""", re.IGNORECASE)
_TORCH_LINE = re.compile(r"(?im)^\s*(torch|torchvision|torchaudio)\s*(?:[<>=!~;\[]|$)")


def _requirement_files(items, root):
    """The requirement strings in pip's arguments or a requirement file's lines `items`, and the index options they
    give (-i, --index-url, --extra-index-url): (requirements, whether an index option was given).  Requirement and
    constraint files they name are read too, relative to `root`, a few levels deep."""
    found, indexed, seen = [], False, set()

    def walk(lines, folder, depth):
        nonlocal indexed
        lines = [str(line).split(" #")[0].strip() for line in lines]
        index = 0
        while index < len(lines):
            line = lines[index]
            if _INDEX_OPTION.match(line):
                indexed = True
            match = _REQUIREMENT_FILE.fullmatch(line) or _REQUIREMENT_FILE.match(line)
            if match and line.startswith("-"):
                name = match.group(2)
                if not name and index + 1 < len(lines):
                    index += 1
                    name = lines[index]
                path = os.path.join(folder or ".", name)
                if depth < 5 and name and path not in seen:
                    seen.add(path)
                    try:
                        with open(path, encoding="utf-8", errors="replace") as handle:
                            walk(handle.read(1 << 20).splitlines(), os.path.dirname(path), depth + 1)
                    except OSError:
                        pass
            elif line and not line.startswith("#"):
                found.append(line)
            index += 1

    walk(list(items), root, 0)
    return found, indexed


def wants_torch(requirements, root=None):
    """Whether an install of `requirements` (pip's arguments: requirement strings, "-r FILE", or "." for the project
    in `root`) names torch, torchvision or torchaudio itself.  A project that gets torch only through another
    package does not: the index is given for the packages an install names."""
    found, _ = _requirement_files(requirements, root)
    for item in found:
        if requirement_name(item) in TORCH_PROJECTS:   # (canonical, or None for an option, a path or a URL)
            return True
        folder = os.path.join(root or ".", item)
        if item in (".", "./") or (requirement_name(item) is None and os.path.isdir(folder)):
            for name in ("pyproject.toml", "setup.cfg", "setup.py"):
                try:
                    with open(os.path.join(folder, name), encoding="utf-8", errors="replace") as handle:
                        text = handle.read(1 << 20)
                except OSError:
                    continue
                # (setup.cfg lists install_requires one to a line, unquoted)
                if _TORCH_IN_FILE.search(text) or (name == "setup.cfg" and _TORCH_LINE.search(text)):
                    return True
    return False


def pip_config_files(environment):
    """The configuration files pip reads in `environment`, as pip finds them: $PIP_CONFIG_FILE (os.devnull: none at
    all), the global, user and site files."""
    named = environment.get("PIP_CONFIG_FILE")
    if named == os.devnull:
        return []
    home = environment.get("HOME") or os.path.expanduser("~")
    xdg = environment.get("XDG_CONFIG_HOME") or os.path.join(home, ".config")
    files = [os.path.join(d, "pip", "pip.conf") for d in (environment.get("XDG_CONFIG_DIRS") or "/etc/xdg").split(os.pathsep) if d]
    files += ["/etc/pip.conf", os.path.join(home, ".pip", "pip.conf"), os.path.join(xdg, "pip", "pip.conf"),
              os.path.join(home, "Library", "Application Support", "pip", "pip.conf"),
              os.path.join(sys.prefix, "pip.conf")]
    return files + ([named] if named else [])


def configured_index(pip_options=(), environment=None, requirements=(), root=None):
    """Why the install already has an index of its own choosing, or "": PIP_INDEX_URL or PIP_EXTRA_INDEX_URL in
    `environment` (os.environ by default), an index option among `pip_options` or in a requirement file the install
    reads, or index-url or extra-index-url in a pip configuration file.  PyTorch's index is then not added: it would
    serve every package next to the index the workflow chose (pip takes the newest version from any index)."""
    environment = os.environ if environment is None else environment
    for name in ("PIP_INDEX_URL", "PIP_EXTRA_INDEX_URL"):
        if (environment.get(name) or "").strip():
            return f"{name} is set"
    if any(_INDEX_OPTION.match(str(option)) for option in pip_options):
        return "the install names an index"
    if _requirement_files(requirements, root)[1]:
        return "a requirement file names an index"
    for path in pip_config_files(environment):
        parser = configparser.RawConfigParser()
        try:
            parser.read(path, encoding="utf-8")
        except (configparser.Error, OSError, UnicodeError):
            continue
        for section in parser.sections():
            if any(parser.has_option(section, key) for key in ("index-url", "index_url", "extra-index-url", "extra_index_url")):
                return f"pip's configuration names an index ({path})"
    return ""


class TorchIndex:
    """The extra index (TORCH_INDEXES[setting]) that an install of a project's dependencies gives pip when it names
    torch, torchvision or torchaudio (wants_torch), so that torch comes from PyTorch's builds for the CPU alone
    (torch==2.16.0 is satisfied by 2.16.0+cpu, the same version with a local label) instead of the build for GPUs
    with its CUDA libraries.  pip takes each project's newest version from any index it reads, so the index is given
    to no other install, and to none where the workflow configured an index of its own (configured_index).  Whether
    the index answers (index_answers) is checked once, before the first pip call that would get it; when it does
    not, every call goes without it, exactly as with "pypi", rather than wait for pip's retries.  record() says what
    was done."""

    def __init__(self, setting, check=None):
        if setting not in TORCH_INDEXES:
            raise ValueError(f"the torch index is one of {', '.join(TORCH_INDEXES)}, not {setting!r}")
        self.setting, self.url, self.check = setting, TORCH_INDEXES[setting], check or index_answers
        self.why, self.used = None, False   # why: None until checked, then "" (it answers) or why it does not
        self.configured = ""   # why an install went without it: the workflow configured an index (configured_index)

    def options(self, pip_options=(), environment=None, requirements=(), root=None):
        """The options to add to a pip call that has `pip_options`, runs with `environment` (os.environ by default)
        and installs `requirements` (pip's arguments; requirement files and "." are read relative to `root`): the
        extra index only when they name torch, torchvision or torchaudio, pip reads an index there
        (reads_no_index), and no index was configured; otherwise none, and nothing is fetched for it."""
        if not self.url or reads_no_index(pip_options, environment) or not wants_torch(requirements, root):
            return []
        configured = configured_index(pip_options, environment, requirements, root)
        if configured:
            self.configured = configured
            return []
        if self.why is None:
            self.why = self.check(self.url)
        if self.why:
            return []
        self.used = True
        return ["--extra-index-url", self.url]

    def record(self):
        """{"torch_index": the setting, "torch_index_used": whether a pip call got the extra index,
        "torch_index_unreachable": why not, when the index did not answer, and "torch_index_configured": why not,
        when the workflow configured an index of its own}."""
        out = {"torch_index": self.setting, "torch_index_used": self.used}
        if self.why:
            out["torch_index_unreachable"] = self.why
        if self.configured:
            out["torch_index_configured"] = self.configured
        return out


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
