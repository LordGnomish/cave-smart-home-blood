"""Native research public-source and dependency boundary; no package installation.

A small complementary local check, NOT a replacement for a full secret scanner.
Only tracked regular files are inspected; do not print secret values.
"""
from __future__ import annotations

import ast
import hashlib
import json
import pathlib
from pathlib import Path, PurePosixPath
import re
import stat
import subprocess
import sys
import tomllib

MAX_FILE = 1_048_576
MAX_TOTAL = 20 * MAX_FILE
BANNED_PARTS = frozenset({
    "models", "weights", "checkpoints", "runs", "outputs",
    "generated", "data", "wandb", ".cache", "__pycache__", ".venv", "venv",
})
BANNED_SUFFIXES = frozenset({
    ".key", ".pem", ".p12", ".pfx", ".safetensors", ".gguf", ".bin",
    ".pt", ".pth", ".ckpt", ".npz", ".jsonl", ".log", ".onnx",
    ".h5", ".mlmodel", ".sqlite", ".sqlite3", ".pyc",
})
DEPENDENCY_FILES = re.compile(
    r"(?i)(?:requirements[^/]*\.(?:txt|in|lock)|poetry\.lock|uv\.lock|Pipfile(?:\.lock)?|setup\.py|setup\.cfg|environment\.ya?ml|pdm\.lock|conda-lock\.ya?ml|Cargo\.(?:toml|lock)|package(?:-lock)?\.json|pnpm-lock\.yaml|yarn\.lock|go\.(?:mod|sum)|Package\.(?:swift|resolved)|Gemfile(?:\.lock)?|composer\.(?:json|lock)|blood\.toml|rattle\.toml|Dockerfile(?:\..*)?)\Z"
)
APPLICATION_MODULES = frozenset()
HAS_PYTHON_REFERENCE = False
# Exact docs-only tooling surface. Prefix allowances would admit application source
# and dependency manifests while reporting SCA N/A. Additions need explicit review.
DOCS_ONLY_TOOLING = frozenset({
    "security/check_repository.py", "security/test_repository_guard.py",
    "security/test_scope_adversarial.py", ".github/workflows/security.yml",
})
RULES = (
    ("private-key", re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH |DSA |PGP )?PRIVATE KEY-----")),
    ("github-token", re.compile(r"\b(?:gh[pousr]_[A-Za-z0-9]{30,}|github_pat_[A-Za-z0-9_]{40,})\b")),
    ("aws-key", re.compile(r"\b(?:AKIA|ASIA)[A-Z0-9]{16}\b")),
    ("slack-token", re.compile(r"\bxox[baprs]-[A-Za-z0-9-]{20,}\b")),
    ("literal-credential", re.compile(
        r"""(?ix)\b(?:api[_-]?key|client[_-]?secret|access[_-]?token|password)\s*[:=]\s*['"][A-Za-z0-9_./+\-=]{12,}['"]"""
    )),
)


class GuardError(ValueError):
    pass


def source_path(path: str) -> PurePosixPath:
    p = PurePosixPath(path)
    if p.is_absolute() or path != p.as_posix() or any(x in (".", "..") for x in p.parts):
        raise GuardError("noncanonical tracked path")
    if len(path) > 512 or any(ord(c) < 32 or ord(c) == 127 for c in path):
        raise GuardError("invalid tracked path")
    low = p.name.lower()
    if any(part.lower() in BANNED_PARTS for part in p.parts):
        raise GuardError("private/generated path")
    if p.suffix.lower() in BANNED_SUFFIXES or low.startswith((".env", "credentials", "secrets")):
        raise GuardError("private/secret/model artifact path")
    if DEPENDENCY_FILES.fullmatch(p.name):
        raise GuardError("dependency manifest requires approved lock/audit update")
    return p


def check_text(path: str, data: bytes) -> list[str]:
    if len(data) > MAX_FILE or b"\x00" in data:
        raise GuardError("oversized or non-text tracked file")
    text = data.decode("utf-8", errors="strict")
    findings = [name for name, regex in RULES if regex.search(text)]
    if path.endswith(".py") and "/" not in path:
        tree = ast.parse(text, filename=path)
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                modules = [name.name.split(".")[0] for name in node.names]
            elif isinstance(node, ast.ImportFrom) and node.level == 0:
                modules = [str(node.module).split(".")[0]]
            else:
                continue
            if any(m not in sys.stdlib_module_names and m not in APPLICATION_MODULES for m in modules):
                findings.append("non-stdlib application import")
    return findings


def check_dependency_policy(raw: bytes) -> None:
    config = tomllib.loads(raw.decode("utf-8"))
    project = config.get("project")
    if type(project) is not dict or project.get("dependencies") != []:
        raise GuardError("nonzero/missing/dynamic application dependency declaration")
    if project.get("optional-dependencies") or project.get("dynamic"):
        raise GuardError("optional/dynamic dependencies require a lock and SCA gate")
    if config.get("build-system") != {"requires": ["setuptools>=61"], "build-backend": "setuptools.build_meta"} or "dependency-groups" in config:
        raise GuardError("build/dependency changes require a lock and SCA gate")
    if set(config.get("tool", {}).get("setuptools", {}).get("py-modules", [])) != APPLICATION_MODULES:
        raise GuardError("module declaration changed; update scanner scope")


def tracked_files(root: Path) -> list[tuple[str, str]]:
    # Fixed local git metadata command only. This is repository guard tooling,
    # separate from the application and never driven by model prompts.
    result = subprocess.run(
        ["git", "-C", str(root), "ls-files", "--stage", "-z"],
        check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
        timeout=15,
    )
    files = []
    for item in result.stdout.split(b"\x00"):
        if not item:
            continue
        meta, rawpath = item.split(b"\t", 1)
        mode, _, stage = meta.decode("ascii").split(" ")
        if mode not in {"100644", "100755"} or stage != "0":
            raise GuardError("tracked symlink, submodule or conflict")
        files.append((mode, rawpath.decode("utf-8", errors="strict")))
    if not files:
        raise GuardError("no tracked files")
    return files


MANIFEST = "security/native-admission.json"
DEPENDENCY_NAMES = {"package.blood", "workspace.blood"}

def _unique_pairs(pairs):
    out = {}
    for key, value in pairs:
        if key in out:
            raise ValueError("duplicate admission member")
        out[key] = value
    return out

def _safe_path(value):
    if type(value) is not str or not value or len(value) > 512:
        raise ValueError("invalid admitted path")
    path = pathlib.PurePosixPath(value)
    if path.is_absolute() or path.as_posix() != value or any(p in (".", "..") for p in path.parts):
        raise ValueError("invalid admitted path")
    if any(ord(c) < 32 or ord(c) == 127 for c in value) or "\\" in value:
        raise ValueError("invalid admitted path")
    return path

def verify_native_admission(root, tracked):
    """Only exact explicit file/mode admission; hard bans are independent."""
    manifest = root / MANIFEST
    if not manifest.exists():
        if manifest.is_symlink() or MANIFEST in {p for _, p in tracked}:
            raise ValueError("missing admission manifest")
        return False
    if (manifest.is_symlink() or manifest.resolve(strict=True) != manifest
            or not manifest.is_file() or not 0 < manifest.stat().st_size <= 256 * 1024):
        raise ValueError("invalid admission manifest")
    raw = json.loads(manifest.read_text(encoding="utf-8"), object_pairs_hook=_unique_pairs)
    if type(raw) is not dict or set(raw) != {"version", "files"} or type(raw["version"]) is not int or raw["version"] != 1:
        raise ValueError("invalid admission schema")
    entries = raw["files"]
    if type(entries) is not list or not 1 <= len(entries) <= 1024:
        raise ValueError("invalid admission entries")
    expected = {}
    for entry in entries:
        if type(entry) is not dict:
            raise ValueError("invalid admission entry")
        name, mode = entry.get("path"), entry.get("mode")
        p = _safe_path(name)
        dep = p.name in DEPENDENCY_NAMES
        keys = {"path", "mode", "sha256"} if dep else {"path", "mode"}
        if set(entry) != keys or mode != "100644" or name in expected:
            raise ValueError("invalid or duplicate admission entry")
        expected[name] = mode
        if dep:
            digest = entry["sha256"]
            file = root.joinpath(*p.parts)
            if (type(digest) is not str or re.fullmatch(r"[a-f0-9]{64}", digest) is None
                    or file.resolve(strict=True) != file or not file.is_file()
                    or file.stat().st_size > 2 * 1024 * 1024
                    or hashlib.sha256(file.read_bytes()).hexdigest() != digest):
                raise ValueError("dependency manifest digest mismatch")
    if MANIFEST not in expected:
        raise ValueError("admission manifest is not tracked")
    actual = {}
    for mode, name in tracked:
        _safe_path(name)
        if name in actual:
            raise ValueError("duplicate tracked path")
        actual[name] = mode
    if actual != expected:
        raise ValueError("native source inventory differs from reviewed admission")
    return True


def run(root: Path) -> None:
    total = 0
    findings = []
    raw_project = None
    tracked = tracked_files(root)
    # Preserve the hard path bans before evaluating native admission.
    if any(name == MANIFEST for _, name in tracked):
        for _, name in tracked:
            source_path(name)
    native_scope = verify_native_admission(root, tracked)
    for mode, name in tracked:
        try:
            src = source_path(name)
            if not HAS_PYTHON_REFERENCE and not native_scope:
                if name not in DOCS_ONLY_TOOLING and not (src.suffix == ".md" or name in {"LICENSE", ".gitignore"}):
                    raise GuardError("new runtime source or tooling requires explicit security coverage")
                if name not in DOCS_ONLY_TOOLING and mode != "100644":
                    raise GuardError("executable documentation is outside source-only scope")
            if HAS_PYTHON_REFERENCE and "/" not in name and src.suffix == ".py" and src.stem not in APPLICATION_MODULES:
                raise GuardError("new Python module requires explicit scanner scope")
            path = root.joinpath(*src.parts)
            # Do not follow tracked symlinks or symlinked parents.
            if path.resolve(strict=True) != path or not stat.S_ISREG(path.lstat().st_mode):
                raise GuardError("non-regular tracked path")
            if path.stat().st_size > MAX_FILE:
                raise GuardError("oversized tracked file")
            with path.open("rb") as f:
                data = f.read(MAX_FILE + 1)
            total += len(data)
            if total > MAX_TOTAL:
                raise GuardError("tracked scan size limit")
            for finding in check_text(name, data):
                findings.append((name, finding))
            if name == "pyproject.toml":
                raw_project = data
        except (OSError, UnicodeError, GuardError, SyntaxError) as exc:
            # Print path/rule only, never matched secret or file contents.
            reason = str(exc) if isinstance(exc, GuardError) else type(exc).__name__
            findings.append((name, reason))
    if HAS_PYTHON_REFERENCE and raw_project is None:
        findings.append(("pyproject.toml", "missing dependency declaration"))
    elif HAS_PYTHON_REFERENCE:
        try:
            check_dependency_policy(raw_project)
        except (GuardError, ValueError, UnicodeError):
            findings.append(("pyproject.toml", "dependency policy needs approved lock + SCA"))
    if findings:
        for path, rule in findings:
            print(f"DENY {path!r}: {rule}", file=sys.stderr)
        raise SystemExit(1)
    print("Tracked source/public-data boundary passed.")
    if HAS_PYTHON_REFERENCE:
        print("SCA: zero Python application dependencies; build tooling and native compiler are not covered. No package build/install in this lane.")
    elif native_scope:
        print("SCA: approved source manifest digests only; compiler/runtime SCA and SBOM not established.")
    else:
        print("SCA: N/A on documentation-only main; runtime source introduction requires updated coverage.")


if __name__ == "__main__":
    try:
        # Derive repository root from this checked-in script, not input arguments.
        run(Path(__file__).resolve().parents[1])
    except (OSError, subprocess.SubprocessError, UnicodeError, GuardError, ValueError) as exc:
        # Avoid dumping underlying subprocess stderr or raw data.
        print(f"Repository guard failed: {type(exc).__name__}", file=sys.stderr)
        raise SystemExit(1)
