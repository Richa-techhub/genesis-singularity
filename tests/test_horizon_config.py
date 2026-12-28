"""Verify root Horizon submission configuration, Dockerfile, and .dockerignore."""

from __future__ import annotations

from pathlib import Path
import re
import unittest

REPO_ROOT = Path(__file__).resolve().parents[1]

REQUIRED_TOP_LEVEL_KEYS = (
    "team",
    "languages",
    "build",
    "strategy",
    "backtest",
    "engine",
    "bot",
    "reported",
)

EXPECTED_PLACEHOLDERS: dict[str, list[str]] = {
    "build": ["image"],
    "strategy": ["prices", "weights"],
    "backtest": ["prices", "weights", "cash", "cost", "out"],
    "engine": ["port"],
    "bot": ["host", "port"],
}

EXPECTED_ENTRYPOINTS: dict[str, str] = {
    "strategy": "research/main.py",
    "backtest": "backtester/main.py",
    "engine": "exchange/main.py",
    "bot": "bots/main.py",
}

EXPECTED_REPORTED = {
    "bot_summary": "results/bot_summary.csv",
    "scenario_claims": "results/backtest_summary.csv",
}

PLACEHOLDER_RE = re.compile(r"\{([^{}]+)\}")
SECRET_PATTERN_RE = re.compile(
    r"(login[_-]?code|password|passwd|secret|token|api[_-]?key|credential|ghp_|github_pat_|AKIA)",
    re.IGNORECASE,
)


def parse_horizon_yaml(path: Path) -> tuple[dict[str, str], dict[str, str]]:
    """Parse horizon.yaml's single-level keys and reported block using stdlib only."""
    top_level: dict[str, str] = {}
    reported: dict[str, str] = {}
    in_reported = False

    for raw_line in path.read_text(encoding="utf-8").splitlines():
        if not raw_line.strip() or raw_line.lstrip().startswith("#"):
            continue
        if raw_line.startswith((" ", "\t")):
            if not in_reported:
                raise AssertionError(f"Unexpected indented line outside 'reported': {raw_line!r}")
            key, sep, value = raw_line.strip().partition(":")
            if not sep:
                raise AssertionError(f"Malformed reported entry: {raw_line!r}")
            reported[key.strip()] = value.strip()
            continue

        in_reported = False
        key, sep, value = raw_line.partition(":")
        if not sep:
            raise AssertionError(f"Malformed top-level line: {raw_line!r}")
        key = key.strip()
        value = value.strip()
        top_level[key] = value
        if key == "reported":
            if value:
                raise AssertionError("'reported' must be a mapping block rather than a scalar")
            in_reported = True

    return top_level, reported


class TestHorizonFoundation(unittest.TestCase):
    """Validate Step 2 Horizon foundation files without runtime dependencies."""

    def test_horizon_yaml_exists_and_has_exact_team_and_keys(self) -> None:
        horizon_path = REPO_ROOT / "horizon.yaml"
        self.assertTrue(horizon_path.is_file(), "Root horizon.yaml must exist")

        top_level, reported = parse_horizon_yaml(horizon_path)
        for key in REQUIRED_TOP_LEVEL_KEYS:
            self.assertIn(key, top_level, f"Missing top-level key: {key}")

        self.assertEqual(top_level["team"], "tectonic")
        self.assertRegex(top_level["team"], r"^[a-z0-9-]+$")
        self.assertEqual(top_level["languages"], "[python]")
        self.assertEqual(reported, EXPECTED_REPORTED)

    def test_horizon_commands_preserve_placeholders_and_repo_paths(self) -> None:
        top_level, _ = parse_horizon_yaml(REPO_ROOT / "horizon.yaml")

        for key, expected_fields in EXPECTED_PLACEHOLDERS.items():
            cmd = top_level[key]
            self.assertTrue(cmd, f"Command for '{key}' must be non-empty")
            actual_fields = PLACEHOLDER_RE.findall(cmd)
            self.assertEqual(
                actual_fields,
                expected_fields,
                f"Placeholders mismatch for '{key}': got {actual_fields}, expected {expected_fields}",
            )

        self.assertEqual(top_level["build"], "docker build -t {image} -f Dockerfile .")
        for key, script_rel in EXPECTED_ENTRYPOINTS.items():
            self.assertIn(script_rel, top_level[key])
            self.assertNotIn("starters/", top_level[key])

    def test_horizon_yaml_contains_no_secrets_or_login_codes(self) -> None:
        text = (REPO_ROOT / "horizon.yaml").read_text(encoding="utf-8")
        self.assertIsNone(
            SECRET_PATTERN_RE.search(text),
            "horizon.yaml must not contain credentials, login codes, tokens, or API keys",
        )

    def test_dockerfile_and_dockerignore_basics(self) -> None:
        dockerfile_path = REPO_ROOT / "Dockerfile"
        dockerignore_path = REPO_ROOT / ".dockerignore"
        self.assertTrue(dockerfile_path.is_file(), "Root Dockerfile must exist")
        self.assertTrue(dockerignore_path.is_file(), "Root .dockerignore must exist")

        dockerfile_lines = [
            line.strip()
            for line in dockerfile_path.read_text(encoding="utf-8").splitlines()
            if line.strip() and not line.strip().startswith("#")
        ]
        self.assertIn("FROM python:3.13-slim", dockerfile_lines)
        self.assertIn("WORKDIR /app", dockerfile_lines)
        self.assertTrue(any("requirements.txt" in line for line in dockerfile_lines))
        self.assertTrue(any("pip install" in line for line in dockerfile_lines))
        self.assertIn("COPY . .", dockerfile_lines)

        ignore_entries = {
            line.strip()
            for line in dockerignore_path.read_text(encoding="utf-8").splitlines()
            if line.strip() and not line.strip().startswith("#")
        }
        for required_ignore in (".git", ".venv", "data/raw", "data/processed", "data/logs", "docs", ".env", "*.key"):
            self.assertIn(required_ignore, ignore_entries)
        for must_keep in ("requirements.txt", "tests", "data/reference", "README.md", "VALIDATION.md"):
            self.assertNotIn(must_keep, ignore_entries)


if __name__ == "__main__":
    unittest.main()
