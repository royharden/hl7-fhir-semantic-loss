"""A later process reads the ledger the shipped CLI wrote.

Builder-authored developer check only. Not independent, held-out, or clinical acceptance.
"""

import json
import os
import subprocess
import sys
from pathlib import Path

from h7loss.gen import generate_case
from .helpers import write_json

ROOT = Path(__file__).resolve().parents[2]
SRC = ROOT / "src"


def run_cli(*args, cwd):
    env = os.environ.copy()
    env["PYTHONPATH"] = str(SRC) + os.pathsep + env.get("PYTHONPATH", "")
    env["PYTEST_DISABLE_PLUGIN_AUTOLOAD"] = "1"
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    completed = subprocess.run(
        [sys.executable, "-c", "import sys; from h7loss.cli import app; app(sys.argv[1:])", *map(str, args)],
        cwd=cwd,
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    assert completed.returncode == 0, (completed.returncode, completed.stdout, completed.stderr)
    return json.loads(completed.stdout)


def test_shipped_cli_ledger_readback_in_a_later_process(tmp_path):
    case = generate_case("dev-01", 1)
    source = tmp_path / "developer.hl7"
    source.write_bytes(case["raw"])
    dictionary = write_json(tmp_path / "dictionary.json", case["dictionary"])
    fixtures = write_json(tmp_path / "mock.json", {
        "case_id": case["case_id"],
        "config_id": "builder-restart-v1",
        "model": "authored-mock-only",
        "responses": [{"outcome": "success", "text": json.dumps({
            "bundle": {"resourceType": "Bundle", "type": "collection", "entry": []},
            "dispositions": []})}],
    })
    ledger = tmp_path / "mock.sqlite"
    written = run_cli(
        "mock-map", source, "--dictionary", dictionary, "--fixtures", fixtures, "--ledger", ledger,
        cwd=tmp_path,
    )
    assert written["namespace"] == "authored-mock"
    assert written["result"]["outcome"] == "produced"
    assert written["ledger"]["attempts"]
    assert written["ledger"]["spent"] == 0
    readback = run_cli("ledger-report", ledger, cwd=tmp_path)
    assert readback["status"] == "supplied_accounting_unverified"
    assert readback["ledger"] == written["ledger"]
    assert readback["ledger"]["attempts"][0]["attempt_id"]
    assert readback["ledger"]["events"]
