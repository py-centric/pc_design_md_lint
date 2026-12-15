"""Adapter implementations for pc_design_md_lint (Hexagonal Architecture).

Concrete implementations of driven ports using Python stdlib.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any, ClassVar

from .domain import Violation
from .ports import FileDiscoveryPort, FileReaderPort, ReporterPort, SkillPackPort


class StdlibFileReader(FileReaderPort):
    """File reader using Python stdlib."""

    def read_file(self, path: Path) -> str:
        """Read file content as UTF-8 string."""
        return path.read_text(encoding="utf-8")

    def read_stdin(self) -> str:
        """Read from standard input."""
        return sys.stdin.read()


class GlobFileDiscovery(FileDiscoveryPort):
    """File discovery using glob patterns."""

    _COMMON_SUFFIXES = frozenset({".md", ".markdown", ".html", ".htm", ".css", ".json"})

    def discover(self, paths: list[Path], patterns: list[str]) -> list[Path]:
        """Discover files matching patterns."""
        discovered = []
        seen = set()

        for root in paths:
            if not root.exists():
                continue
            if root.is_file():
                self._maybe_add_file(root, patterns, discovered, seen)
                continue

            for pattern in patterns:
                for file_path in root.rglob(pattern):
                    self._maybe_add_file(file_path, patterns, discovered, seen)

        return sorted(discovered)

    def _maybe_add_file(self, file_path: Path, patterns: list[str], discovered: list[Path], seen: set[Path]) -> None:
        """Add file to discovered if it matches patterns and not already seen."""
        if not file_path.is_file() or file_path in seen:
            return
        if self._matches_patterns(file_path, patterns):
            discovered.append(file_path)
            seen.add(file_path)

    def _matches_patterns(self, path: Path, patterns: list[str]) -> bool:
        """Check if path matches any pattern."""
        suffix = path.suffix.lower()
        if suffix in self._COMMON_SUFFIXES:
            return True

        for pattern in patterns:
            if path.match(pattern):
                return True

        return False


class JsonStdoutReporter(ReporterPort):
    """JSON reporter writing to stdout."""

    def __init__(self, pretty: bool = False) -> None:
        """Initialize reporter.

        Args:
            pretty: Whether to pretty-print JSON.
        """
        self.pretty = pretty

    def report(self, violations: list[Violation]) -> None:
        """Report violations as JSON array to stdout."""
        output = [v.to_dict() for v in violations]
        if self.pretty:
            json.dump(output, sys.stdout, indent=2)
        else:
            json.dump(output, sys.stdout, separators=(",", ":"))
        sys.stdout.write("\n")


class TeaSkillPackGenerator(SkillPackPort):
    """Generates .tea skill pack for the linter rules."""

    RULE_DEFINITIONS: ClassVar[list[dict[str, Any]]] = [
        {
            "id": "cdn-link",
            "name": "CDN Link Detection",
            "description": "Forbids CDN links in design specs",
            "severity": "error",
            "categories": ["security", "reliability"],
        },
        {
            "id": "google-sdk-residual",
            "name": "Google SDK Residual Detection",
            "description": "Forbids banned Google SDK packages and API-key tokens; geometry vertex/vertices identifiers are exempt",
            "severity": "error",
            "categories": ["security", "sovereignty"],
        },
        {
            "id": "unicode-em-dash",
            "name": "Unicode Em-Dash",
            "description": "Forbids Unicode em-dash (U+2014)",
            "severity": "error",
            "categories": ["encoding", "compatibility"],
        },
        {
            "id": "unicode-en-dash",
            "name": "Unicode En-Dash",
            "description": "Forbids Unicode en-dash (U+2013)",
            "severity": "error",
            "categories": ["encoding", "compatibility"],
        },
        {
            "id": "contrast-ratio-aaa",
            "name": "WCAG AAA Contrast Ratio",
            "description": "Enforces 7:1 contrast ratio for normal text",
            "severity": "error",
            "categories": ["accessibility", "wcag"],
        },
        {
            "id": "contrast-ratio-aa-large",
            "name": "WCAG AA Large Text Contrast",
            "description": "Enforces 4.5:1 contrast ratio for large text",
            "severity": "warning",
            "categories": ["accessibility", "wcag"],
        },
        {
            "id": "missing-reduced-motion",
            "name": "Missing Prefers-Reduced-Motion",
            "description": "Requires prefers-reduced-motion guard for animations",
            "severity": "warning",
            "categories": ["accessibility", "calm-mode"],
        },
        {
            "id": "slop-gradient",
            "name": "Slop Gradient Detection",
            "description": "Detects non-semantic gradients (>2 stops, raw angles)",
            "severity": "warning",
            "categories": ["design-quality", "anti-slop"],
        },
        {
            "id": "slop-animation",
            "name": "Slop Animation Detection",
            "description": "Detects animations without reduced-motion consideration",
            "severity": "warning",
            "categories": ["design-quality", "anti-slop"],
        },
        {
            "id": "slop-tailwind",
            "name": "Tailwind Utility Classes",
            "description": "Forbids Tailwind utility classes in design specs",
            "severity": "error",
            "categories": ["design-quality", "anti-slop"],
        },
        {
            "id": "slop-generic",
            "name": "Generic Descriptors",
            "description": "Flags meaningless descriptors without measurable criteria",
            "severity": "warning",
            "categories": ["design-quality", "anti-slop"],
        },
        {
            "id": "slop-ai-mark",
            "name": "AI-Generated Markers",
            "description": "Detects AI-generated content markers",
            "severity": "error",
            "categories": ["design-quality", "anti-slop"],
        },
        {
            "id": "m3e-semantic-naming",
            "name": "M3E Semantic Token Naming",
            "description": "Enforces semantic (not presentational) token names",
            "severity": "error",
            "categories": ["design-tokens", "m3e"],
        },
        {
            "id": "m3e-no-raw-hex",
            "name": "M3E No Raw Hex Colors",
            "description": "Forbids raw hex colors in token definitions",
            "severity": "error",
            "categories": ["design-tokens", "m3e"],
        },
        {
            "id": "m3e-no-magic-numbers",
            "name": "M3E No Magic Numbers",
            "description": "Forbids magic numbers (raw pixel values, etc.)",
            "severity": "warning",
            "categories": ["design-tokens", "m3e"],
        },
    ]

    def emit(self, rules: list[dict[str, Any]], out_dir: Path) -> None:
        """Emit .tea skill pack files."""
        out_dir.mkdir(parents=True, exist_ok=True)

        # Use provided rules or defaults
        rule_defs = rules if rules else self.RULE_DEFINITIONS

        # Generate .tea/skill.yaml
        skill_yaml = self._generate_skill_yaml(rule_defs)
        (out_dir / "skill.yaml").write_text(skill_yaml, encoding="utf-8")

        # Generate .tea/rules.md
        rules_md = self._generate_rules_md(rule_defs)
        (out_dir / "rules.md").write_text(rules_md, encoding="utf-8")

        # Generate .tea/lint.sh (executable wrapper)
        lint_sh = self._generate_lint_sh()
        lint_path = out_dir / "lint.sh"
        lint_path.write_text(lint_sh, encoding="utf-8")
        lint_path.chmod(0o755)

    def _generate_skill_yaml(self, rules: list[dict[str, Any]]) -> str:
        """Generate skill.yaml content."""
        lines = [
            "name: pc-design-md-lint",
            "version: 0.1.0",
            "description: PyCentric design.md anti-AI-slop linter skill pack",
            "author: PyCentric",
            "license: MIT",
            "rules:",
        ]
        for rule in rules:
            lines.append(f"  - id: {rule['id']}")
            lines.append(f"    name: {rule['name']}")
            lines.append(f"    description: {rule['description']}")
            lines.append(f"    severity: {rule['severity']}")
            lines.append(f"    categories: {rule['categories']}")
        return "\n".join(lines) + "\n"

    def _generate_rules_md(self, rules: list[dict[str, Any]]) -> str:
        """Generate rules.md documentation."""
        lines = [
            "# pc-design-md-lint Rules",
            "",
            "This document describes all linting rules enforced by pc-design-md-lint.",
            "",
        ]
        for rule in rules:
            lines.append(f"## {rule['id']}: {rule['name']}")
            lines.append("")
            lines.append(f"**Severity**: {rule['severity']}")
            lines.append(f"**Categories**: {', '.join(rule['categories'])}")
            lines.append("")
            lines.append(rule['description'])
            lines.append("")
        return "\n".join(lines)

    def _generate_lint_sh(self) -> str:
        """Generate executable lint.sh wrapper."""
        return '''#!/usr/bin/env bash
# pc-design-md-lint wrapper for .tea skill pack
# Usage: ./lint.sh [paths...]

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
BINARY="${SCRIPT_DIR}/../pc_design_md_lint"

if [[ ! -x "${BINARY}" ]]; then
    echo "Error: pc_design_md_lint binary not found at ${BINARY}" >&2
    echo "Build it with: cargo build --release" >&2
    exit 1
fi

exec "${BINARY}" "$@"
'''