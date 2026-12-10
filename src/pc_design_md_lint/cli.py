"""CLI driver for pc_design_md_lint.

Implements the command-line interface using Python stdlib argparse.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from .adapters import GlobFileDiscovery, JsonStdoutReporter, StdlibFileReader, TeaSkillPackGenerator
from .domain import RuleId, Severity, Violation, validate_file
from .ports import (
    FileDiscoveryPort,
    FileReaderPort,
    LintUseCase,
    ReporterPort,
    SkillPackPort,
    SkillPackUseCase,
)


class LintUseCaseImpl(LintUseCase):
    """Implementation of linting use case."""

    def __init__(
        self,
        file_reader: FileReaderPort,
        file_discovery: FileDiscoveryPort,
        reporter: ReporterPort,
    ) -> None:
        self.file_reader = file_reader
        self.file_discovery = file_discovery
        self.reporter = reporter

    def _get_default_patterns(self) -> list[str]:
        """Get default file patterns for discovery."""
        return ["*.md", "*.markdown", "*.html", "*.htm", "*.css", "*.json"]

    def _discover_files(self, paths: list[Path], patterns: list[str]) -> list[Path]:
        """Discover files matching patterns."""
        effective_patterns = patterns if patterns else self._get_default_patterns()
        return self.file_discovery.discover(paths, effective_patterns)

    def _lint_file(self, file_path: Path) -> list[Violation]:
        """Lint a single file and return violations."""
        try:
            content = self.file_reader.read_file(file_path)
            return validate_file(content, str(file_path))
        except OSError as e:
            return [Violation(
                file=str(file_path),
                line=1,
                column=1,
                rule_id=RuleId.CDN_LINK,
                severity=Severity.ERROR,
                message=f"Failed to read file: {e}",
                fix_hint="Check file permissions and path",
            )]

    def _collect_violations(self, files: list[Path]) -> list[Violation]:
        """Collect violations from all files."""
        all_violations: list[Violation] = []
        for file_path in files:
            all_violations.extend(self._lint_file(file_path))
        return all_violations

    def _determine_exit_code(self, violations: list[Violation], fail_on_warn: bool) -> int:
        """Determine exit code based on violations."""
        has_errors = any(v.severity == Severity.ERROR for v in violations)
        has_warnings = any(v.severity == Severity.WARNING for v in violations)

        if has_errors:
            return 1
        if fail_on_warn and has_warnings:
            return 1
        return 0

    def execute(
        self,
        paths: list[Path],
        patterns: list[str],
        fail_on_warn: bool,
        format_json: bool,
    ) -> int:
        """Execute linting on discovered files."""
        files = self._discover_files(paths, patterns)

        if not files:
            if format_json:
                self.reporter.report([])
            return 0

        all_violations = self._collect_violations(files)
        self.reporter.report(all_violations)
        return self._determine_exit_code(all_violations, fail_on_warn)


class SkillPackUseCaseImpl(SkillPackUseCase):
    """Implementation of skill pack generation use case."""

    def __init__(self, skill_pack_generator: SkillPackPort) -> None:
        self.skill_pack_generator = skill_pack_generator

    def execute(self, out_dir: Path) -> int:
        """Execute skill pack generation."""
        try:
            self.skill_pack_generator.emit([], out_dir)
            return 0
        except OSError as e:
            print(f"Error generating skill pack: {e}", file=sys.stderr)
            return 1


def create_parser() -> argparse.ArgumentParser:
    """Create argument parser."""
    parser = argparse.ArgumentParser(
        prog="pc_design_md_lint",
        description="PyCentric design.md anti-AI-slop linter",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  pc_design_md_lint                    # Lint current directory
  pc_design_md_lint design.md          # Lint specific file
  pc_design_md_lint --fail-on-warn     # Fail on warnings too
  pc_design_md_lint --format json      # Output JSON (default)
  pc_design_md_lint --skill-pack .tea  # Generate .tea skill pack
        """,
    )

    parser.add_argument(
        "paths",
        nargs="*",
        default=["."],
        help="Files or directories to lint (default: current directory)",
    )

    parser.add_argument(
        "--pattern", "-p",
        action="append",
        default=[],
        help="Glob pattern for file discovery (can be repeated)",
    )

    parser.add_argument(
        "--fail-on-warn",
        action="store_true",
        help="Exit with error code on warnings",
    )

    parser.add_argument(
        "--format",
        choices=["json"],
        default="json",
        help="Output format (default: json)",
    )

    parser.add_argument(
        "--pretty",
        action="store_true",
        help="Pretty-print JSON output",
    )

    parser.add_argument(
        "--skill-pack",
        metavar="DIR",
        help="Generate .tea skill pack in DIR and exit",
    )

    parser.add_argument(
        "--version",
        action="version",
        version="%(prog)s 0.1.0",
    )

    return parser


def main(argv: list[str] | None = None) -> int:
    """Main CLI entry point."""
    parser = create_parser()
    args = parser.parse_args(argv)

    # Handle skill pack generation
    if args.skill_pack:
        out_dir = Path(args.skill_pack)
        generator = TeaSkillPackGenerator()
        use_case = SkillPackUseCaseImpl(generator)
        return use_case.execute(out_dir)

    # Normal linting
    paths = [Path(p) for p in args.paths]
    file_reader = StdlibFileReader()
    file_discovery = GlobFileDiscovery()
    reporter = JsonStdoutReporter(pretty=args.pretty)
    use_case = LintUseCaseImpl(file_reader, file_discovery, reporter)

    return use_case.execute(
        paths=paths,
        patterns=args.pattern,
        fail_on_warn=args.fail_on_warn,
        format_json=args.format == "json",
    )


if __name__ == "__main__":
    sys.exit(main())