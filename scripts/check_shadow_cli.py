import json
import pathlib
import subprocess
import sys

binary = pathlib.Path(sys.argv[1]).resolve()
fixture = json.loads(pathlib.Path("fixtures/common-predicates-v1.json").read_text())
for case in fixture["cases"]:
    if case["predicate"] == "may_propose":
        args = case["args"] + [0, 1]
    else:
        args = [True, True, False, True, True, False] + case["args"]
    result = subprocess.run([str(binary), *[str(int(x)) for x in args]], capture_output=True, timeout=5)
    assert result.returncode == 0 and not result.stderr, (case["id"], result.returncode)
    assert json.loads(result.stdout) == {"may_propose": case["expected"], "mode": "shadow_only"}, case["id"]
    print("CLI PASS", case["id"])
for args in ([], ["2","1","0","1","1","0","0","1"], ["1","1","0","1","1","0","-1","1"], ["1","1","0","1","1","0","0","4294967296"], ["1","1","0","1","1","0","0","1","extra"]):
    result = subprocess.run([str(binary), *args], capture_output=True, timeout=5)
    assert result.returncode == 2 and not result.stdout, (args, result.returncode)
print("CLI 16 valid and 5 invalid cases PASS; no device access")
