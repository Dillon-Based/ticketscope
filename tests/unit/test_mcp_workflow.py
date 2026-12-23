"""Workflow and script wiring for the MCP server (story 4.1), on the file text."""

import os
import re
import subprocess
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlsplit

import pytest
import yaml

from tests import kind
from tests.target import REPO
from tests.unit.test_dense_expanded import _run_kind_up

WORKFLOWS = REPO / ".github" / "workflows"
MCP_E2E = WORKFLOWS / "mcp-e2e.yml"
CI = WORKFLOWS / "ci.yml"
KIND_UP = REPO / "scripts" / "kind-up.sh"
KIND_PATHS = REPO / ".github" / "kind-paths.yml"


def test_mcp_e2e_runs_on_pull_request_through_kind_deploy_behind_the_kind_filter() -> None:
    text = MCP_E2E.read_text(encoding="utf-8")
    assert re.search(r"^on:\n  pull_request:\n", text, re.MULTILINE)
    assert "uses: ./.github/workflows/_kind-deploy.yml" in text
    assert "needs: changes" in text
    assert "filters: .github/kind-paths.yml" in text
    assert "enabled: ${{ needs.changes.outputs.kind == 'true' }}" in text
    assert "eval_enabled" not in text


def test_kind_paths_kind_list_includes_the_mcp_tests() -> None:
    text = KIND_PATHS.read_text(encoding="utf-8")
    kind = text.split("\ncontainers:")[0]
    assert "  - 'tests/mcp/**'\n" in kind


def test_ci_charts_job_lists_the_mcp_chart_tests() -> None:
    assert "tests/unit/test_chart_mcp.py" in CI.read_text(encoding="utf-8")


def test_kind_up_restarts_and_waits_for_mcp() -> None:
    text = KIND_UP.read_text(encoding="utf-8")
    assert "get deploy/ticketscope-mcp" in text
    assert 'DEPLOYED_MCP_IMAGE" == "$APP_IMAGE"' in text
    assert "rollout restart deploy/ticketscope-mcp" in text
    assert "rollout status deploy/ticketscope-mcp" in text
    # The wait comes before the script returns to its caller: before the Gateway address step.
    assert text.index("rollout status deploy/ticketscope-mcp") < text.index("# 7. Gateway address")


# The main suite excludes the api scale-down file, which runs last on its own (R-009).
MAIN = "pytest -m kind tests/mcp --deselect tests/mcp/test_unreachable_api.py"
CHECK_STEPS = [
    f"uv auth= run {MAIN} --deselect tests/mcp/test_auth_kind.py"
    " --junitxml=reports/mcp-auth-off.xml",
    "kind-up MCP_AUTH=1 TAG=sha GITHUB_ENV=",
    f"uv auth=1 run {MAIN} --junitxml=reports/mcp-auth-on.xml",
    "uv auth=1 run pytest -m kind tests/mcp/test_unreachable_api.py"
    " --junitxml=reports/mcp-unreachable.xml",
]


def _run_check(tmp_path: Path, fail_at: int) -> tuple[int, list[str]]:
    """The workflow's `check`, run as `_kind-deploy.yml` runs it, on stubs; the `fail_at`-th
    command (from 1; 0 for none) exits 1. Returns the exit code and the commands that ran."""
    log = tmp_path / "calls.log"
    record = (
        '#!/usr/bin/env bash\necho "{line}" >> "$STUB_LOG"\n'
        '[[ "$(wc -l < "$STUB_LOG")" -ne "$FAIL_AT" ]]\n'
    )
    (tmp_path / "bin").mkdir()
    (tmp_path / "scripts").mkdir()
    for path, line in (
        ("bin/uv", "uv auth=${TICKETSCOPE_MCP_AUTH:-} $*"),
        ("scripts/kind-up.sh", "kind-up MCP_AUTH=$MCP_AUTH TAG=$TAG GITHUB_ENV=$GITHUB_ENV"),
    ):
        (tmp_path / path).write_text(record.replace("{line}", line), encoding="utf-8")
        (tmp_path / path).chmod(0o755)
    workflow = yaml.safe_load(MCP_E2E.read_text(encoding="utf-8"))
    proc = subprocess.run(
        ["bash", "-c", workflow["jobs"]["mcp-e2e"]["with"]["check"]],
        cwd=tmp_path,
        env={
            "PATH": f"{tmp_path / 'bin'}{os.pathsep}/usr/bin:/bin",
            "STUB_LOG": str(log),
            "FAIL_AT": str(fail_at),
            "GITHUB_SHA": "sha",
            "GITHUB_ENV": "/runner/env",
        },
        timeout=30,
        check=False,
    )
    return proc.returncode, log.read_text("utf-8").splitlines()


def test_the_check_runs_the_suite_with_auth_off_then_on_then_the_unreachable_case(
    tmp_path: Path,
) -> None:
    assert _run_check(tmp_path, fail_at=0) == (0, CHECK_STEPS)


@pytest.mark.criterion("ticketscope--e6-s5--AC-5")
@pytest.mark.parametrize("step", range(1, len(CHECK_STEPS) + 1))
def test_a_failure_in_any_step_of_the_check_fails_it(tmp_path: Path, step: int) -> None:
    code, ran = _run_check(tmp_path, fail_at=step)
    assert code != 0
    assert ran == CHECK_STEPS[:step]


def test_kind_up_turns_mcp_auth_on_only_when_asked(tmp_path: Path) -> None:
    off = _run_kind_up(tmp_path / "off", {})
    assert not any("mcp.auth" in call or "stub-issuer" in call for call in off)
    on = _run_kind_up(tmp_path / "on", {"MCP_AUTH": "1"})
    [upgrade] = [c for c in on if c.startswith("helm ") and "upgrade --install ticketscope " in c]
    assert "--set mcp.auth.enabled=true --set mcp.auth.stubIssuer.enabled=true" in upgrade
    [wait] = [c for c in on if "rollout status deploy/ticketscope-stub-issuer" in c]
    assert on.index(upgrade) < on.index(wait)


def test_auth_headers_are_empty_unless_the_auth_phase_is_on(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    commands: list[list[str]] = []

    def run(command: list[str], **_: Any) -> subprocess.CompletedProcess[str]:
        commands.append(command)
        return subprocess.CompletedProcess(command, 0, '{"access_token": "a.b.c"}', "")

    monkeypatch.setattr(subprocess, "run", run)
    monkeypatch.delenv("TICKETSCOPE_MCP_AUTH", raising=False)
    assert kind.mcp_auth_headers() == {}
    assert commands == []

    monkeypatch.setenv("TICKETSCOPE_MCP_AUTH", "1")
    headers = kind.mcp_auth_headers()
    assert headers == {"Authorization": "Bearer a.b.c"}
    assert "a.b.c" not in repr(headers), "pytest prints reprs when a test fails"
    kind.mint_token(aud="http://x.test/y?z", exp="")
    urls = [urlsplit(command[-1]) for command in commands]
    assert {url.path for url in urls} == {
        "/api/v1/namespaces/ticketscope/services/ticketscope-stub-issuer:80/proxy/mint"
    }
    assert parse_qs(urls[1].query, keep_blank_values=True) == {
        "aud": ["http://x.test/y?z"],
        "exp": [""],
    }
