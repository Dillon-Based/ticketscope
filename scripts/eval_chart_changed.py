#!/usr/bin/env python3
"""Whether a chart change can move an eval score.

The decision is docs/decisions/adr-eval-runs-when-it-can-matter.md.

    python3 scripts/eval_chart_changed.py --base <commit>

Renders the ticketscope chart as eval.yml deploys it, at `--base` and in the working tree, and
prints `chart=false` when both render the same objects, else `chart=true`, for $GITHUB_OUTPUT.
Objects from `IGNORED_TEMPLATES` are left out; every other template counts, a new one included.
Anything that stops the comparison prints `chart=true`: when in doubt, the eval runs.

Standard library only, so CI runs it without installing the project. Needs git and helm.
"""

import argparse
import io
import re
import subprocess
import sys
import tarfile
import tempfile
from pathlib import Path

CHART = "deploy/charts/ticketscope"
# Not read by migrate, load, eval or the database they use. Keep this list short.
IGNORED_TEMPLATES = frozenset(
    {"api.yaml", "mcp.yaml", "stub-issuer.yaml", "backup.yaml", "scheduledbackup.yaml"}
)
SOURCE = re.compile(r"^# Source: ticketscope/templates/(\S+)$", re.MULTILINE)
# The read-only role's password is random in every render.
PASSWORD = re.compile(r'^(\s+password: )"[A-Za-z0-9]{32}"$', re.MULTILINE)


def render(root: Path) -> list[str]:
    """The objects that can move a score, from the chart under `root`, in render order."""
    chart = root / CHART
    out = subprocess.run(
        ["helm", "template", "ticketscope", str(chart), "--namespace", "ticketscope",
         "-f", str(chart / "values-kind.yaml"), "--set", "eval.enabled=true",
         "--set-string", "image.app.tag=t", "--set-string", "image.postgres.tag=18-t"],
        check=True, capture_output=True, text=True, timeout=60,
    ).stdout  # fmt: skip
    kept: list[str] = []
    for document in re.split(r"^---$", out, flags=re.MULTILINE):
        if not document.strip():
            continue
        source = SOURCE.search(document)
        if source is None or source.group(1) not in IGNORED_TEMPLATES:
            kept.append(PASSWORD.sub(r"\1<random>", document.strip()))
    if not any("name: ticketscope-eval\n" in document for document in kept):
        raise ValueError("the render has no eval Job")
    return kept


def changed(base: str, repo: Path) -> bool:
    archive = subprocess.run(
        ["git", "archive", "--format=tar", base, CHART],
        cwd=repo, check=True, capture_output=True, timeout=60,
    ).stdout  # fmt: skip
    with tempfile.TemporaryDirectory() as scratch:
        with tarfile.open(fileobj=io.BytesIO(archive)) as tar:
            tar.extractall(scratch, filter="data")
        return render(Path(scratch)) != render(repo)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base", required=True, help="commit to compare the working tree with")
    parser.add_argument("--repo", type=Path, default=Path(__file__).resolve().parent.parent)
    args = parser.parse_args(argv)
    try:
        result = changed(args.base, args.repo)
    except Exception as error:
        detail = getattr(error, "stderr", None) or error
        print(f"eval_chart_changed: cannot compare, so the eval runs: {detail}", file=sys.stderr)
        result = True
    print(f"chart={'true' if result else 'false'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
