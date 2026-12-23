"""scripts/eval_chart_changed.py: a chart change runs the eval when it can move a score, and
whenever the comparison cannot be made. On a copy of the real chart in a scratch repository."""

import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from tests.target import REPO

CHART = "deploy/charts/ticketscope"

pytestmark = pytest.mark.skipif(shutil.which("helm") is None, reason="needs helm")


def _git(repo: Path, *args: str) -> str:
    identity = (
        "-c",
        "user.name=t",
        "-c",
        "user.email=t@example.test",
        "-c",
        "commit.gpgsign=false",
    )
    return subprocess.run(
        ["git", *identity, *args], cwd=repo, check=True, capture_output=True, text=True
    ).stdout.strip()


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    shutil.copytree(REPO / CHART, tmp_path / CHART)
    _git(tmp_path, "init", "-q")
    _git(tmp_path, "add", ".")
    _git(tmp_path, "commit", "-qm", "base")
    return tmp_path


def _output(repo: Path, base: str = "HEAD", *, compared: bool = True) -> str:
    """The script's output. A failed comparison also says true, so `compared` tells them apart."""
    script = REPO / "scripts" / "eval_chart_changed.py"
    done = subprocess.run(
        [sys.executable, str(script), "--base", base, "--repo", str(repo)],
        check=True,
        capture_output=True,
        text=True,
        timeout=60,
    )
    assert ("cannot compare" not in done.stderr) == compared, done.stderr
    return done.stdout


def _edit(repo: Path, name: str, old: str, new: str) -> None:
    path = repo / CHART / name
    text = path.read_text(encoding="utf-8")
    assert old in text, (name, old)
    path.write_text(text.replace(old, new, 1), encoding="utf-8")


def test_an_unchanged_chart_does_not_run_the_eval(repo: Path) -> None:
    assert _output(repo) == "chart=false\n"


@pytest.mark.parametrize(
    ("name", "old", "new"),
    [
        ("values-kind.yaml", "  replicas: 2", "  replicas: 3"),
        ("templates/mcp.yaml", "periodSeconds: 10", "periodSeconds: 11"),
        ("templates/api.yaml", "kind: Deployment", "kind: Deployment # x"),
        ("files/stub-issuer.py", "Test only.", "For tests only."),
    ],
)
def test_a_change_the_eval_never_reads_does_not_run_it(
    repo: Path, name: str, old: str, new: str
) -> None:
    _edit(repo, name, old, new)
    assert _output(repo) == "chart=false\n"


@pytest.mark.parametrize(
    ("name", "old", "new"),
    [
        ("templates/jobs.yaml", 'command: ["ticketscope-load"]', 'command: ["other"]'),
        ("templates/jobs.yaml", 'command: ["ticketscope-eval"]', 'command: ["other"]'),
        ("templates/jobs.yaml", 'command: ["ticketscope-migrate"]', 'command: ["other"]'),
        ("templates/database.yaml", "      - pg_textsearch\n", "      - other\n"),
        ("values.yaml", 'snapshot:\n  version: "', 'snapshot:\n  version: "9'),
        ("values-kind.yaml", "storageClass: standard", "storageClass: other"),
    ],
)
def test_a_change_to_what_the_eval_uses_runs_it(repo: Path, name: str, old: str, new: str) -> None:
    _edit(repo, name, old, new)
    assert _output(repo) == "chart=true\n"


def test_a_new_template_runs_the_eval(repo: Path) -> None:
    (repo / CHART / "templates" / "extra.yaml").write_text(
        "apiVersion: v1\nkind: ConfigMap\nmetadata:\n  name: extra\n", encoding="utf-8"
    )
    assert _output(repo) == "chart=true\n"


def test_a_comparison_that_fails_runs_the_eval(repo: Path) -> None:
    assert _output(repo, base="0" * 40, compared=False) == "chart=true\n"
    _edit(repo, "templates/jobs.yaml", "{{- if .Values.eval.enabled }}", "{{- if }}")
    assert _output(repo, compared=False) == "chart=true\n"


def test_an_eval_job_missing_on_both_sides_runs_the_eval(repo: Path) -> None:
    _edit(repo, "templates/jobs.yaml", "{{- if .Values.eval.enabled }}", "{{- if false }}")
    _git(repo, "commit", "-qam", "no eval job")
    assert _output(repo, compared=False) == "chart=true\n"
