import contextlib,io,pathlib,subprocess,tempfile,unittest
from check_repository import run,check_dependency_policy,HAS_PYTHON_REFERENCE
class GuardScope(unittest.TestCase):
 def fake_checkout(self,path,content):
  with tempfile.TemporaryDirectory() as tmp:
   root=pathlib.Path(tmp).resolve();subprocess.run(['git','-C',str(root),'init','-q'],check=True)
   f=root/path;f.parent.mkdir(parents=True,exist_ok=True);f.write_text(content)
   (root/'README.md').write_text('Synthetic documentation.\n');subprocess.run(['git','-C',str(root),'add','--all'],check=True)
   with contextlib.redirect_stdout(io.StringIO()),contextlib.redirect_stderr(io.StringIO()):run(root)
 def test_docs_only_unreviewed_native_under_security(self):
  with self.assertRaises(SystemExit):self.fake_checkout('security/unreviewed.blood','fn fictional() {}\n')
 def test_docs_only_unreviewed_manifest_under_security(self):
  for p in ('security/package.blood','security/workspace.blood','security/package.lock','security/MODULE.bazel','security/pyproject.toml','.github/workflows/package.blood','security/requirements.in'):
   with self.subTest(path=p),self.assertRaises(SystemExit):self.fake_checkout(p,'synthetic manifest\n')
 def test_docs_only_unreviewed_script_under_workflow(self):
  with self.assertRaises(SystemExit):self.fake_checkout('.github/workflows/unreviewed.py','import imaginary_fixture_dependency\n')
 def test_reviewed_workflow_and_docs_shapes(self):
  self.fake_checkout('.github/workflows/security.yml','name: fixture\n');self.fake_checkout('docs/fake.md','synthetic\n')
 def test_foreign_tool_table_dormant(self):
  self.assertFalse(HAS_PYTHON_REFERENCE)
  raw=b'[project]\ndependencies=[]\n[build-system]\nrequires=["setuptools>=61"]\nbuild-backend="setuptools.build_meta"\n[tool.uv.sources]\nfixture={git="https://example.invalid/fixture"}\n'
  # This helper is dormant for docs-only Blood; the actual guarded path must reject it.
  with self.assertRaises(SystemExit):self.fake_checkout('security/pyproject.toml',raw.decode())
if __name__=='__main__':unittest.main()
