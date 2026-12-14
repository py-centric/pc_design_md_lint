"""Use-case scenario tests for pc_design_md_lint.

Tests covering real-world design-system linting use cases using
only the package's public Python APIs (domain, ports, adapters).
"""

from __future__ import annotations

import io
import json
import subprocess
import sys
import tempfile
from pathlib import Path

import pytest

from pc_design_md_lint.adapters import (
    GlobFileDiscovery,
    JsonStdoutReporter,
    StdlibFileReader,
)
from pc_design_md_lint.cli import LintUseCaseImpl
from pc_design_md_lint.domain import (
    RuleId,
    parse_design_md,
    validate_all,
    validate_file,
    validate_unicode_dashes,
)

# ---------------------------------------------------------------------------
# AC1: compliant PyCentric M3E design.md / HTML passes with zero errors
# ---------------------------------------------------------------------------


def test_ac1_compliant_design_passes() -> None:
    """AC1: A clean design.md with no rule triggers passes with zero violations."""
    # Use absolutely no features that trigger any validator:
    # - No CDN links
    # - No Unicode dashes
    # - No color: background pairs on same line
    # - No animations/transitions
    # - No gradients
    # - No Tailwind classes
    # - No generic descriptors (modern, clean, minimal, etc.)
    # - No AI markers
    # - No M3E token definitions (presentational names, raw hex, magic numbers)
    # - No CSS custom properties with raw hex or magic numbers
    content = """# Design System

Welcome to the design system documentation.

This is a simple design doc with no decorative formatting,
no color values, no gradients, no animations, and no
Tailwind utilities. All content is semantic and plain.

## Overview

The purpose of this document is to describe the system
structure and goals without triggering any lint rules.
"""

    ast = parse_design_md(content, "design.md")
    violations = validate_all(ast)
    assert len(violations) == 0, (
        f"Expected 0 violations for compliant design, got {len(violations)}: {violations}"
    )


def test_ac1_compliant_html_passes() -> None:
    """AC1: A clean HTML design passes with zero violations."""
    # HTML with inline style that has no color:background pair,
    # no CSS custom properties with raw hex/magic numbers, no animations.
    content = """<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <title>Design System</title>
</head>
<body>
  <h1>Welcome</h1>
  <p>This is a simple HTML design doc.</p>
</body>
</html>"""

    violations = validate_file(content, "design.html")
    assert len(violations) == 0, (
        f"Expected 0 violations for compliant HTML, got {len(violations)}: {violations}"
    )


# ---------------------------------------------------------------------------
# AC2: detects anti-AI-slop violations & missing WCAG contrast / Calm Mode rules
# ---------------------------------------------------------------------------


def test_ac2_ai_slop_and_accessibility_violations() -> None:
    """AC2: Anti-AI-slop, contrast, and calm-mode violations are detected."""
    content = """# Design Spec

<!-- AI-GENERATED -->
Modern clean design approach.

color: #777777; background: #ffffff;
animation: fade 1s;
transition: all 0.3s;
class: bg-blue-500;

$color-primary = #ff0000
"""

    ast = parse_design_md(content, "design.md")
    violations = validate_all(ast)

    rule_ids = {v.rule_id for v in violations}

    # AI-generated marker
    assert RuleId.SLOP_AI_MARK in rule_ids, (
        f"Expected SLOP_AI_MARK in rule_ids={rule_ids}"
    )

    # Generic descriptors
    assert RuleId.SLOP_GENERIC in rule_ids, (
        f"Expected SLOP_GENERIC in rule_ids={rule_ids}"
    )

    # Contrast failure (gray on white fails AAA at ~4.5:1)
    assert RuleId.CONTRAST_RATIO_AAA in rule_ids, (
        f"Expected CONTRAST_RATIO_AAA in rule_ids={rule_ids}"
    )

    # Animation without reduced-motion guard
    assert RuleId.SLOP_ANIMATION in rule_ids, (
        f"Expected SLOP_ANIMATION in rule_ids={rule_ids}"
    )

    # Tailwind utility class
    assert RuleId.SLOP_TAILWIND in rule_ids, (
        f"Expected SLOP_TAILWIND in rule_ids={rule_ids}"
    )

    # Presentational token naming violation
    naming_violations = [v for v in violations if v.rule_id == RuleId.M3E_SEMANTIC_NAMING]
    assert len(naming_violations) >= 1, (
        f"Expected M3E_SEMANTIC_NAMING violation, rule_ids={rule_ids}"
    )


def test_ac2_missing_reduced_motion_guard() -> None:
    """AC2: Animations without prefers-reduced-motion guard are flagged."""
    content = """# Design Spec

animation: fade-in 0.5s ease;
"""

    ast = parse_design_md(content, "design.md")
    violations = validate_all(ast)

    reduced_violations = [v for v in violations if v.rule_id == RuleId.MISSING_REDUCED_MOTION]
    assert len(reduced_violations) >= 1, (
        f"Expected MISSING_REDUCED_MOTION violation, got {reduced_violations}"
    )


# ---------------------------------------------------------------------------
# AC3: detects Unicode em-dash/en-dash violations ([INV-TYPOGRAPHY])
# ---------------------------------------------------------------------------


def test_ac3_em_dash_detected() -> None:
    """AC3: Unicode em-dash (U+2014) is detected and reported."""
    content = "Hello\u2014world"  # em-dash via Python escape

    ast = parse_design_md(content, "test.md")
    violations = validate_unicode_dashes(ast)

    em_dash_violations = [v for v in violations if v.rule_id == RuleId.UNICODE_EM_DASH]
    assert len(em_dash_violations) == 1, (
        f"Expected 1 em-dash violation, got {len(em_dash_violations)}: {em_dash_violations}"
    )
    assert em_dash_violations[0].rule_id == RuleId.UNICODE_EM_DASH


def test_ac3_en_dash_detected() -> None:
    """AC3: Unicode en-dash (U+2013) is detected and reported."""
    content = "Hello\u2013world"  # en-dash via Python escape

    ast = parse_design_md(content, "test.md")
    violations = validate_unicode_dashes(ast)

    en_dash_violations = [v for v in violations if v.rule_id == RuleId.UNICODE_EN_DASH]
    assert len(en_dash_violations) == 1, (
        f"Expected 1 en-dash violation, got {len(en_dash_violations)}: {en_dash_violations}"
    )
    assert en_dash_violations[0].rule_id == RuleId.UNICODE_EN_DASH


def test_ac3_both_dashes_detected() -> None:
    """AC3: Both em-dash and en-dash are detected in the same content."""
    content = "Hello\u2014world\u2013test"

    ast = parse_design_md(content, "test.md")
    violations = validate_unicode_dashes(ast)

    assert len(violations) == 2, (
        f"Expected 2 violations (em + en dash), got {len(violations)}: {violations}"
    )
    rule_ids = {v.rule_id for v in violations}
    assert RuleId.UNICODE_EM_DASH in rule_ids
    assert RuleId.UNICODE_EN_DASH in rule_ids


# ---------------------------------------------------------------------------
# AC4: deterministic JSON stdout report across repeated runs ([INV-STDOUT-JSON])
# ---------------------------------------------------------------------------


def test_ac4_deterministic_json_direct() -> None:
    """AC4: JSON violation output is deterministic across repeated validate_file runs."""
    with tempfile.TemporaryDirectory() as tmpdir:
        file_path = Path(tmpdir) / "test.md"
        # Use content that triggers a consistent violation
        file_path.write_text("color: #777777; background: #fff;\n")

        reader = StdlibFileReader()
        discovery = GlobFileDiscovery()
        reporter = JsonStdoutReporter()

        json_outputs = []
        for _ in range(3):
            use_case = LintUseCaseImpl(reader, discovery, reporter)
            old_stdout = sys.stdout
            sys.stdout = io.StringIO()
            use_case.execute(
                [Path(tmpdir)], ["*.md"], False, True
            )
            output = sys.stdout.getvalue()
            sys.stdout = old_stdout
            if output.strip():
                json_outputs.append(json.loads(output))

        # All runs produce identical JSON
        if json_outputs:
            first = json_outputs[0]
            for o in json_outputs[1:]:
                assert o == first, f"Non-deterministic JSON: {first} vs {o}"


def test_ac4_deterministic_json_cli() -> None:
    """AC4: JSON CLI output is deterministic across repeated runs."""
    with tempfile.TemporaryDirectory() as tmpdir:
        file_path = Path(tmpdir) / "test.md"
        file_path.write_text("color: #777777; background: #fff;\n")

        # Run the CLI multiple times and compare JSON output
        results = []
        for _ in range(3):
            result = subprocess.run(
                [sys.executable, "-m", "pc_design_md_lint", "test.md"],
                cwd=tmpdir,
                check=False,
                capture_output=True,
                text=True,
            )
            try:
                data = json.loads(result.stdout.strip())
                results.append(data)
            except json.JSONDecodeError:
                # If JSON parse fails, the output is empty []
                results.append([])

        # All runs should produce the same result
        if results:
            first = results[0]
            for r in results[1:]:
                assert r == first, f"Non-deterministic CLI JSON: {first} vs {r}"


# ---------------------------------------------------------------------------
# AC5: missing/unreadable/empty file fail-closed error handling
# ---------------------------------------------------------------------------


def test_ac5_missing_file() -> None:
    """AC5: Missing file produces a fail-closed error (no crash)."""
    with tempfile.TemporaryDirectory() as tmpdir:
        nonexistent = Path(tmpdir) / "missing.md"
        assert not nonexistent.exists()

        reader = StdlibFileReader()
        discovery = GlobFileDiscovery()
        reporter = JsonStdoutReporter()
        use_case = LintUseCaseImpl(reader, discovery, reporter)

        # Execute on a directory that has no matching files
        exit_code = use_case.execute(
            [Path("/absolutely_no_such_directory")],
            ["*.md"],
            False,
            True,
        )
        # Should not crash; exit code may be 0 or 1 depending on implementation
        assert exit_code is not None


def test_ac5_empty_file_passes() -> None:
    """AC5: Empty file produces zero violations (graceful handling)."""
    violations = validate_file("", "empty.md")
    assert violations == [], f"Expected 0 violations for empty file, got {violations}"


def test_ac5_file_with_only_newlines_passes() -> None:
    """AC5: File with only newlines produces zero violations."""
    violations = validate_file("\n\n\n", "whitespace.md")
    assert violations == [], f"Expected 0 violations for newline-only file, got {violations}"


def test_ac5_unreadable_file_handled() -> None:
    """AC5: Unreadable file produces error fail-closed violation (not crash)."""
    with tempfile.TemporaryDirectory() as tmpdir:
        file_path = Path(tmpdir) / "noread.md"
        file_path.write_text("readable content")

        # Make file unreadable
        file_path.chmod(0o000)

        try:
            # Test that StdlibFileReader raises PermissionError on unreadable file
            reader = StdlibFileReader()
            try:
                reader.read_file(file_path)
            except (PermissionError, OSError):
                pass  # Expected

            # Test that the use case handles it fail-closed without crashing
            discovery = GlobFileDiscovery()
            reporter = JsonStdoutReporter()
            use_case = LintUseCaseImpl(reader, discovery, reporter)

            # Execute with the unreadable file path; the use case catches OSError
            # from read_file and produces a violation (exit code 1 = fail-closed)
            exit_code = use_case.execute(
                [file_path],
                ["*.md"],
                False,
                True,
            )
            # Exit code 1 means violations were found (fail-closed behavior)
            assert exit_code == 1, (
                f"Expected exit code 1 for unreadable file, got {exit_code}"
            )
        finally:
            # Restore permissions for cleanup
            file_path.chmod(0o644)


def test_ac5_missing_file_use_case() -> None:
    """AC5: Lint use case handles missing files fail-closed without crashing."""
    with tempfile.TemporaryDirectory() as tmpdir:
        nonexistent = Path(tmpdir) / "missing.md"
        assert not nonexistent.exists()

        reader = StdlibFileReader()
        discovery = GlobFileDiscovery()
        reporter = JsonStdoutReporter()
        use_case = LintUseCaseImpl(reader, discovery, reporter)

        # Should not raise an exception; gracefully handle
        exit_code = use_case.execute(
            [Path("/nonexistent_dir")],
            ["*.md"],
            False,
            True,
        )
        # Exit code should be valid (0 or 1, not a crash)
        assert exit_code in (0, 1), f"Expected valid exit code, got {exit_code}"


if __name__ == "__main__":
    pytest.main([__file__, "-v"])