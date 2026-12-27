"""Baseline Week 0 repository governance and documentation tests."""

from pathlib import Path
import re
import unittest

REPO_ROOT = Path(__file__).resolve().parents[1]

COMPONENT_DIRS = ("data", "backtester", "exchange", "bots", "research")

EXPECTED_CODEOWNERS = {
    "/data/": "@nishtha1111",
    "/backtester/": "@Vansu18",
    "/exchange/": "@nishtha1111",
    "/bots/": "@Richa-techhub",
    "/research/": "@Vansu18",
}

MD_LINK_RE = re.compile(r"!?\[[^\]]*\]\(([^)]+)\)")


class TestWeek0Governance(unittest.TestCase):
    """Verify Week 0 repository layout, governance files, and Markdown links."""

    def test_required_top_level_files_and_folders_exist(self) -> None:
        required_dirs = [*COMPONENT_DIRS, "tests", ".github", ".github/workflows"]
        for rel_dir in required_dirs:
            path = REPO_ROOT / rel_dir
            self.assertTrue(path.is_dir(), f"Missing required directory: {rel_dir}")

        required_files = [
            "README.md",
            "VALIDATION.md",
            ".gitignore",
            "requirements.txt",
            ".github/CODEOWNERS",
            ".github/pull_request_template.md",
            ".github/workflows/ci.yml",
        ]
        for rel_file in required_files:
            path = REPO_ROOT / rel_file
            self.assertTrue(path.is_file(), f"Missing required file: {rel_file}")

    def test_component_readmes_exist_and_link_validation(self) -> None:
        for component in COMPONENT_DIRS:
            readme = REPO_ROOT / component / "README.md"
            self.assertTrue(readme.is_file(), f"Missing {component}/README.md")
            text = readme.read_text(encoding="utf-8")
            self.assertTrue(text.startswith("# "), f"{component}/README.md must start with a # heading")
            self.assertIn("../VALIDATION.md", text, f"{component}/README.md must link to ../VALIDATION.md")

    def test_codeowners_maps_each_folder_to_validator(self) -> None:
        codeowners_path = REPO_ROOT / ".github" / "CODEOWNERS"
        entries: dict[str, str] = {}
        for raw_line in codeowners_path.read_text(encoding="utf-8").splitlines():
            line = raw_line.strip()
            if not line or line.startswith("#"):
                continue
            parts = line.split()
            self.assertGreaterEqual(len(parts), 2, f"Malformed CODEOWNERS line: {line}")
            entries[parts[0]] = parts[1]

        self.assertEqual(entries, EXPECTED_CODEOWNERS)

    def test_pr_template_contains_required_checkboxes(self) -> None:
        template = (REPO_ROOT / ".github" / "pull_request_template.md").read_text(encoding="utf-8")
        checkbox_lines = [line.strip().lower() for line in template.splitlines() if line.strip().startswith("- [ ]")]
        self.assertTrue(
            any("readme" in line for line in checkbox_lines),
            "PR template must include a checkbox for README updates",
        )
        self.assertTrue(
            any("validation.md" in line for line in checkbox_lines),
            "PR template must include a checkbox for VALIDATION.md entries",
        )
        self.assertTrue(
            any("tests" in line for line in checkbox_lines),
            "PR template must include a checkbox for passing tests",
        )

    def test_gitignore_covers_required_exclusions_without_duplicates(self) -> None:
        lines = (REPO_ROOT / ".gitignore").read_text(encoding="utf-8").splitlines()
        patterns = [line.strip() for line in lines if line.strip() and not line.strip().startswith("#")]
        self.assertEqual(len(patterns), len(set(patterns)), "Duplicate entries found in .gitignore")

        required_patterns = {
            "__pycache__/",
            "build/",
            "dist/",
            "venv/",
            ".venv/",
            ".ipynb_checkpoints/",
            "data/raw/",
            "data/processed/",
            "data/logs/",
            ".env",
            "*.key",
        }
        missing = required_patterns - set(patterns)
        self.assertFalse(missing, f".gitignore missing required patterns: {sorted(missing)}")

    def test_validation_md_contains_required_sections(self) -> None:
        text = (REPO_ROOT / "VALIDATION.md").read_text(encoding="utf-8")
        for heading in ("## Scope and Acceptance", "## Run Record", "## Reproduce", "## Results", "## Limits"):
            self.assertIn(heading, text, f"VALIDATION.md missing section: {heading}")
        self.assertIn("`Not run`", text, "VALIDATION.md should mark unrun checks as Not run")

    def test_markdown_relative_links_resolve(self) -> None:
        markdown_files = [
            REPO_ROOT / "README.md",
            REPO_ROOT / "VALIDATION.md",
            *[REPO_ROOT / component / "README.md" for component in COMPONENT_DIRS],
        ]
        for md_file in markdown_files:
            text = md_file.read_text(encoding="utf-8")
            for match in MD_LINK_RE.finditer(text):
                raw_target = match.group(1).strip()
                if raw_target.startswith(("http://", "https://", "mailto:", "#")):
                    continue
                target_path = raw_target.split("#", 1)[0]
                if not target_path:
                    continue
                resolved = (md_file.parent / target_path).resolve()
                self.assertTrue(
                    resolved.exists(),
                    f"Broken link in {md_file.relative_to(REPO_ROOT)}: {raw_target}",
                )


if __name__ == "__main__":
    unittest.main()
