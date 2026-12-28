import hashlib
import json
import pathlib
import unittest
from check_repository import GuardError, source_path, check_text, check_dependency_policy, APPLICATION_MODULES, HAS_PYTHON_REFERENCE, MANIFEST, verify_native_admission

class GuardTests(unittest.TestCase):
    def test_denies_artifacts(self):
        for path in ("models/demo", "demo.gguf", ".env", "generated/eval.jsonl", "weights/model.bin", "secrets.txt", "foo.pyc", "requirements.txt", "uv.lock", "x.sqlite3", "../bad.py", "Cargo.toml", "package-lock.json", "Dockerfile"):
            with self.subTest(path=path), self.assertRaises(GuardError):
                source_path(path)
    def test_normal_source_paths(self):
        for path in ("src/reconciler.rt", ".github/workflows/security.yml", "docs/architecture.md", "examples/synthetic.json"):
            self.assertEqual(source_path(path).as_posix(), path)
    def test_synthetic_secret_pattern(self):
        self.assertIn("github-token", check_text("example.md", b"gh" + b"p_" + b"A" * 36))
    def test_nonstdlib_import(self):
        self.assertIn("non-stdlib application import", check_text("example.py", b"import imaginary_dependency\n"))
        self.assertEqual(check_text("example.py", b"import json\n"), [])
    def test_dependency_changes_fail_closed(self):
        for raw in (b'[project]\ndependencies=["example"]\n', b'[project]\ndependencies=[]\n', b'[project]\nname="fixture"\n'):
            with self.subTest(raw=raw), self.assertRaises(GuardError):
                check_dependency_policy(raw)

import tempfile
import unittest

class Admission(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = pathlib.Path(self.temp.name).resolve()
        (self.root / "security").mkdir()
        (self.root / "package.blood").write_text("fictional manifest")
        (self.root / "README.md").write_text("fixture")
        self.tracked = [("100644", p) for p in ("README.md", "package.blood", MANIFEST)]
        self.digest = hashlib.sha256((self.root / "package.blood").read_bytes()).hexdigest()
        self.entries = [{"path":"README.md","mode":"100644"},
                        {"path":"package.blood","mode":"100644","sha256":self.digest},
                        {"path":MANIFEST,"mode":"100644"}]
    def write(self, entries=None, version=1):
        (self.root / MANIFEST).write_text(json.dumps({"version":version,"files":self.entries if entries is None else entries}))
    def test_exact(self):
        self.write(); self.assertTrue(verify_native_admission(self.root,self.tracked))
    def test_docs_absent(self):
        self.assertFalse(verify_native_admission(self.root,[("100644","README.md")]))
    def test_missing_tracked_manifest(self):
        with self.assertRaises(ValueError): verify_native_admission(self.root,self.tracked)
    def test_duplicate_json(self):
        (self.root/MANIFEST).write_text('{"version":1,"version":1,"files":[]}')
        with self.assertRaises(ValueError): verify_native_admission(self.root,self.tracked)
    def test_duplicate_entry(self):
        self.write(self.entries+[self.entries[0]])
        with self.assertRaises(ValueError): verify_native_admission(self.root,self.tracked)
    def test_unreviewed_add(self):
        self.write()
        with self.assertRaises(ValueError): verify_native_admission(self.root,self.tracked+[("100644","extra.blood")])
    def test_missing_entry(self):
        self.write()
        with self.assertRaises(ValueError): verify_native_admission(self.root,self.tracked[:-1])
    def test_wrong_mode(self):
        self.write()
        with self.assertRaises(ValueError): verify_native_admission(self.root,[("100755","README.md"),*self.tracked[1:]])
    def test_digest_drift(self):
        self.write(); (self.root/"package.blood").write_text("changed")
        with self.assertRaises(ValueError): verify_native_admission(self.root,self.tracked)
    def test_unapproved_self_hash(self):
        self.write([*self.entries[:2],dict(self.entries[2],sha256=self.digest)])
        with self.assertRaises(ValueError): verify_native_admission(self.root,self.tracked)
    def test_version_bool(self):
        self.write(version=True)
        with self.assertRaises(ValueError): verify_native_admission(self.root,self.tracked)
    def test_manifest_symlink(self):
        (self.root/MANIFEST).symlink_to(self.root/"README.md")
        with self.assertRaises(ValueError): verify_native_admission(self.root,self.tracked)
    def test_path_escape(self):
        self.write([*self.entries,{"path":"../escape","mode":"100644"}])
        with self.assertRaises(ValueError): verify_native_admission(self.root,self.tracked)

class NativeIntegration(unittest.TestCase):
    def make_checkout(self, bad=None):
        import subprocess
        import contextlib
        import io
        from check_repository import run as tracked_or_run
        with tempfile.TemporaryDirectory() as d:
            root = pathlib.Path(d).resolve()
            def git(*args):
                subprocess.run(["git", "-C", str(root), *args], check=True,
                               stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            git("init", "-q")
            git("config", "user.email", "fixture@example.invalid")
            git("config", "user.name", "Synthetic Fixture")
            (root/"README.md").write_text("fictional")
            (root/"package.blood").write_text("fictional manifest")
            (root/"research").mkdir()
            (root/"research"/"fixture.blood").write_text("fictional native source")
            (root/"security").mkdir()
            names = ["README.md", "package.blood", "research/fixture.blood", MANIFEST]
            if bad:
                path, content = bad
                (root/path).write_text(content)
                if path not in names:
                    names.append(path)
            entries = [{"path": p, "mode":"100644",
                        **({"sha256":hashlib.sha256((root/p).read_bytes()).hexdigest()}
                           if pathlib.PurePosixPath(p).name in {"package.blood","workspace.blood"} else {})}
                       for p in names]
            (root/MANIFEST).write_text(json.dumps({"version":1,"files":entries}))
            git("add", "--all")
            git("commit", "-qm", "synthetic exact scope")
            with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
                tracked_or_run(root)

    def test_native_scope_integration(self):
        self.make_checkout()

    def test_hard_path_ban_with_admission(self):
        with self.assertRaises((ValueError,SystemExit)):
            self.make_checkout((".env","invented"))

    def test_secret_check_still_applies(self):
        with self.assertRaises((ValueError,SystemExit)):
            self.make_checkout(("research/fixture.blood", "gh" + "p_" + "A" * 36))
