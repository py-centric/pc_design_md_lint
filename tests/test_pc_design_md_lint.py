"""Tests for pc_design_md_lint.

Comprehensive test suite targeting >=90% branch coverage.
"""

from __future__ import annotations

import json
import tempfile
from pathlib import Path

import pytest

from pc_design_md_lint.adapters import (
    GlobFileDiscovery,
    JsonStdoutReporter,
    StdlibFileReader,
    TeaSkillPackGenerator,
)
from pc_design_md_lint.cli import (
    LintUseCaseImpl,
    SkillPackUseCaseImpl,
    main,
)
from pc_design_md_lint.domain import (
    RuleId,
    Severity,
    SourceSpan,
    Violation,
    _contrast_ratio,
    _hex_to_rgb,
    _parse_color,
    _rgb_to_luminance,
    parse_design_md,
    validate_all,
    validate_cdn_links,
    validate_contrast,
    validate_file,
    validate_google_residuals,
    validate_m3e_tokens,
    validate_reduced_motion,
    validate_slop_ai_mark,
    validate_slop_animations,
    validate_slop_generic,
    validate_slop_gradients,
    validate_slop_tailwind,
    validate_unicode_dashes,
)

# --- Domain Tests ---

class TestViolation:
    """Tests for Violation dataclass."""

    def test_to_dict(self) -> None:
        v = Violation(
            file="test.md",
            line=10,
            column=5,
            rule_id=RuleId.CDN_LINK,
            severity=Severity.ERROR,
            message="Test message",
            fix_hint="Fix it",
        )
        d = v.to_dict()
        assert d["file"] == "test.md"
        assert d["line"] == 10
        assert d["column"] == 5
        assert d["rule_id"] == "cdn-link"
        assert d["severity"] == "error"
        assert d["message"] == "Test message"
        assert d["fix_hint"] == "Fix it"

    def test_to_dict_no_fix_hint(self) -> None:
        v = Violation(
            file="test.md",
            line=10,
            column=5,
            rule_id=RuleId.CDN_LINK,
            severity=Severity.ERROR,
            message="Test message",
        )
        d = v.to_dict()
        assert d["fix_hint"] is None


class TestSourceSpan:
    """Tests for SourceSpan."""

    def test_creation(self) -> None:
        span = SourceSpan(file="test.md", line=1, column=1, length=10)
        assert span.file == "test.md"
        assert span.line == 1
        assert span.column == 1
        assert span.length == 10


class TestParseDesignMd:
    """Tests for parse_design_md."""

    def test_empty_content(self) -> None:
        ast = parse_design_md("", "test.md")
        assert ast.file_path == "test.md"
        assert ast.source == ""
        assert ast.root.type == "document"
        assert len(ast.root.children) == 0

    def test_single_line(self) -> None:
        ast = parse_design_md("Hello world", "test.md")
        assert len(ast.root.children) == 1
        line = ast.root.children[0]
        assert line.type == "line"
        assert line.content == "Hello world"
        assert line.span.line == 1
        assert line.span.column == 1

    def test_multiple_lines(self) -> None:
        content = "Line 1\nLine 2\nLine 3"
        ast = parse_design_md(content, "test.md")
        assert len(ast.root.children) == 3
        assert ast.root.children[0].content == "Line 1"
        assert ast.root.children[1].content == "Line 2"
        assert ast.root.children[2].content == "Line 3"
        assert ast.root.children[0].span.line == 1
        assert ast.root.children[1].span.line == 2
        assert ast.root.children[2].span.line == 3

    def test_trailing_newline(self) -> None:
        ast = parse_design_md("Line 1\n", "test.md")
        assert len(ast.root.children) == 1
        assert ast.root.children[0].content == "Line 1"


class TestColorUtils:
    """Tests for color utility functions."""

    def test_hex_to_rgb_3_digit(self) -> None:
        r, g, b = _hex_to_rgb("#abc")
        assert (r, g, b) == (170, 187, 204)

    def test_hex_to_rgb_6_digit(self) -> None:
        r, g, b = _hex_to_rgb("#ff0000")
        assert (r, g, b) == (255, 0, 0)

    def test_hex_to_rgb_8_digit(self) -> None:
        r, g, b = _hex_to_rgb("#ff0000ff")
        assert (r, g, b) == (255, 0, 0)

    def test_rgb_to_luminance_white(self) -> None:
        lum = _rgb_to_luminance(255, 255, 255)
        assert abs(lum - 1.0) < 0.001

    def test_rgb_to_luminance_black(self) -> None:
        lum = _rgb_to_luminance(0, 0, 0)
        assert abs(lum - 0.0) < 0.001

    def test_rgb_to_luminance_red(self) -> None:
        lum = _rgb_to_luminance(255, 0, 0)
        assert abs(lum - 0.2126) < 0.001

    def test_contrast_ratio_black_white(self) -> None:
        ratio = _contrast_ratio(0.0, 1.0)
        assert abs(ratio - 21.0) < 0.01

    def test_contrast_ratio_same(self) -> None:
        ratio = _contrast_ratio(0.5, 0.5)
        assert abs(ratio - 1.0) < 0.001

    def test_parse_color_hex(self) -> None:
        rgb = _parse_color("#ff0000")
        assert rgb == (255, 0, 0)

    def test_parse_color_rgb(self) -> None:
        rgb = _parse_color("rgb(255, 0, 0)")
        assert rgb == (255, 0, 0)

    def test_parse_color_rgba(self) -> None:
        rgb = _parse_color("rgba(255, 0, 0, 0.5)")
        assert rgb == (255, 0, 0)

    def test_parse_color_invalid(self) -> None:
        assert _parse_color("invalid") is None


class TestValidateCdnLinks:
    """Tests for validate_cdn_links."""

    def test_no_cdn(self) -> None:
        ast = parse_design_md("No CDN here", "test.md")
        violations = validate_cdn_links(ast)
        assert len(violations) == 0

    def test_cdn_jsdelivr(self) -> None:
        ast = parse_design_md("https://cdn.jsdelivr.net/npm/package", "test.md")
        violations = validate_cdn_links(ast)
        assert len(violations) == 1
        assert violations[0].rule_id == RuleId.CDN_LINK

    def test_cdn_unpkg(self) -> None:
        ast = parse_design_md("https://unpkg.com/package@1.0.0", "test.md")
        violations = validate_cdn_links(ast)
        assert len(violations) == 1

    def test_cdn_google_fonts(self) -> None:
        ast = parse_design_md("https://fonts.googleapis.com/css?family=Roboto", "test.md")
        violations = validate_cdn_links(ast)
        assert len(violations) == 1

    def test_cdn_case_insensitive(self) -> None:
        ast = parse_design_md("HTTPS://CDN.JSDELIVR.NET/NPM/PACKAGE", "test.md")
        violations = validate_cdn_links(ast)
        assert len(violations) == 1

    def test_cdn_fonts_gstatic(self) -> None:
        ast = parse_design_md("https://fonts.gstatic.com/s/roboto/v30/font.woff2", "test.md")
        violations = validate_cdn_links(ast)
        assert len(violations) == 1
        assert violations[0].rule_id == RuleId.CDN_LINK

    def test_cdn_googletagmanager(self) -> None:
        ast = parse_design_md("https://googletagmanager.com/gtag/js?id=G-XXXX", "test.md")
        violations = validate_cdn_links(ast)
        assert len(violations) == 1

    def test_cdn_googletagmanager_www(self) -> None:
        ast = parse_design_md("https://www.googletagmanager.com/gtag/js?id=G-XXXX", "test.md")
        violations = validate_cdn_links(ast)
        assert len(violations) == 1

    def test_cdn_google_analytics(self) -> None:
        ast = parse_design_md("https://google-analytics.com/analytics.js", "test.md")
        violations = validate_cdn_links(ast)
        assert len(violations) == 1

    def test_cdn_google_analytics_www(self) -> None:
        ast = parse_design_md("https://www.google-analytics.com/analytics.js", "test.md")
        violations = validate_cdn_links(ast)
        assert len(violations) == 1

    def test_cdn_generativelanguage(self) -> None:
        ast = parse_design_md("https://generativelanguage.googleapis.com/v1beta/models", "test.md")
        violations = validate_cdn_links(ast)
        assert len(violations) == 1


class TestValidateGoogleResiduals:
    """Tests for validate_google_residuals (P0-7 sovereign egress)."""

    def test_no_residuals(self) -> None:
        ast = parse_design_md("No Google SDK here", "test.md")
        assert validate_google_residuals(ast) == []

    def test_google_genai_package(self) -> None:
        ast = parse_design_md('import { GoogleGenAI } from "@google/genai";', "test.md")
        violations = validate_google_residuals(ast)
        assert len(violations) == 1
        assert violations[0].rule_id == RuleId.GOOGLE_SDK_RESIDUAL
        assert violations[0].severity == Severity.ERROR

    def test_vis_gl_react_google_maps(self) -> None:
        ast = parse_design_md('import { APIProvider } from "@vis.gl/react-google-maps";', "test.md")
        violations = validate_google_residuals(ast)
        assert len(violations) == 1
        assert violations[0].rule_id == RuleId.GOOGLE_SDK_RESIDUAL

    def test_types_google_maps(self) -> None:
        ast = parse_design_md('/// <reference types="@types/google.maps" />', "test.md")
        violations = validate_google_residuals(ast)
        assert len(violations) == 1

    def test_gtag_call(self) -> None:
        ast = parse_design_md("gtag('event', 'conversion');", "test.md")
        violations = validate_google_residuals(ast)
        assert len(violations) == 1
        assert violations[0].rule_id == RuleId.GOOGLE_SDK_RESIDUAL

    def test_gtag_window_call(self) -> None:
        ast = parse_design_md("window.gtag('config', 'G-XXXX');", "test.md")
        violations = validate_google_residuals(ast)
        assert len(violations) == 1

    def test_vite_google_maps_api_key(self) -> None:
        ast = parse_design_md("const key = import.meta.env.VITE_GOOGLE_MAPS_API_KEY;", "test.md")
        violations = validate_google_residuals(ast)
        assert len(violations) == 1
        assert violations[0].rule_id == RuleId.GOOGLE_SDK_RESIDUAL

    def test_gemini_api_key(self) -> None:
        ast = parse_design_md("const key = process.env.GEMINI_API_KEY;", "test.md")
        violations = validate_google_residuals(ast)
        assert len(violations) == 1

    def test_gemini_api_key_vite_prefixed(self) -> None:
        ast = parse_design_md("VITE_GEMINI_API_KEY=abc123", "test.md")
        violations = validate_google_residuals(ast)
        assert len(violations) == 1

    def test_gemini_chat_provider(self) -> None:
        ast = parse_design_md("const provider = new GeminiChatProvider();", "test.md")
        violations = validate_google_residuals(ast)
        assert len(violations) == 1
        assert violations[0].rule_id == RuleId.GOOGLE_SDK_RESIDUAL

    def test_gemini_embedding_provider(self) -> None:
        ast = parse_design_md("const embedder = new GeminiEmbeddingProvider();", "test.md")
        violations = validate_google_residuals(ast)
        assert len(violations) == 1

    def test_multiple_residuals(self) -> None:
        content = (
            'import { GoogleGenAI } from "@google/genai";\n'
            "const key = process.env.GEMINI_API_KEY;\n"
            "gtag('event', 'x');\n"
        )
        ast = parse_design_md(content, "test.md")
        violations = validate_google_residuals(ast)
        assert len(violations) == 3
        assert [v.line for v in violations] == [1, 2, 3]

    def test_residual_span_tracking(self) -> None:
        ast = parse_design_md("xx gtag('event');", "test.md")
        violations = validate_google_residuals(ast)
        assert len(violations) == 1
        assert violations[0].line == 1
        # Token is not at line start, so the reported column must reflect the offset.
        assert violations[0].column > 1

    def test_geometry_vertex_passes(self) -> None:
        content = "const vertex = { x: 1, y: 2 };"
        ast = parse_design_md(content, "test.md")
        assert validate_google_residuals(ast) == []

    def test_geometry_vertices_passes(self) -> None:
        content = "const vertices = [vertex, { x: 3, y: 4 }];"
        ast = parse_design_md(content, "test.md")
        assert validate_google_residuals(ast) == []

    def test_geometry_identifiers_compound_passes(self) -> None:
        content = (
            "function addVertex(graph, vertex) { graph.vertices.push(vertex); }\n"
            "const vertexBuffer = [];\n"
            "const verticesList = graph.vertices;\n"
            "class VertexGraph { vertices = []; }\n"
        )
        ast = parse_design_md(content, "test.md")
        assert validate_google_residuals(ast) == []

    def test_geometry_full_pipeline_zero_violations(self) -> None:
        content = (
            "const vertex = { x: 1, y: 2 };\n"
            "const vertices = [vertex, { x: 3, y: 4 }];\n"
            "function addVertex(graph, vertex) { graph.vertices.push(vertex); }\n"
        )
        ast = parse_design_md(content, "geometry.md")
        violations = validate_all(ast)
        assert violations == [], f"Geometry code must yield 0 violations, got {violations}"

    def test_geometry_file_dispatcher_zero_violations(self) -> None:
        content = "const vertices = [];\nfunction addVertex(v) { vertices.push(v); }\n"
        violations = validate_file(content, "geometry.md")
        assert violations == [], f"Geometry code must yield 0 violations, got {violations}"

    def test_banned_token_adjacent_to_geometry_still_flagged(self) -> None:
        # The gtag( token is flagged; the geometry identifier itself is not.
        ast = parse_design_md("const vertex = gtag('event');", "test.md")
        violations = validate_google_residuals(ast)
        assert len(violations) == 1
        assert "gtag" in violations[0].message

    def test_vertex_not_substring_false_positive(self) -> None:
        # Identifiers that merely contain geometry words must not trigger.
        content = "const vertexShader = compile(); const verticesCount = vertices.length;"
        ast = parse_design_md(content, "test.md")
        assert validate_google_residuals(ast) == []


class TestValidateUnicodeDashes:
    """Tests for validate_unicode_dashes."""

    def test_no_dashes(self) -> None:
        ast = parse_design_md("No dashes here", "test.md")
        violations = validate_unicode_dashes(ast)
        assert len(violations) == 0

    def test_em_dash(self) -> None:
        ast = parse_design_md("Hello\u2014world", "test.md")
        violations = validate_unicode_dashes(ast)
        assert len(violations) == 1
        assert violations[0].rule_id == RuleId.UNICODE_EM_DASH

    def test_en_dash(self) -> None:
        ast = parse_design_md("Hello\u2013world", "test.md")
        violations = validate_unicode_dashes(ast)
        assert len(violations) == 1
        assert violations[0].rule_id == RuleId.UNICODE_EN_DASH

    def test_both_dashes(self) -> None:
        ast = parse_design_md("Hello\u2014world\u2013test", "test.md")
        violations = validate_unicode_dashes(ast)
        assert len(violations) == 2

    def test_multiple_lines(self) -> None:
        ast = parse_design_md("Line 1\u2014dash\nLine 2\u2013dash", "test.md")
        violations = validate_unicode_dashes(ast)
        assert len(violations) == 2
        assert violations[0].line == 1
        assert violations[1].line == 2


class TestValidateContrast:
    """Tests for validate_contrast."""

    def test_no_colors(self) -> None:
        ast = parse_design_md("No colors here", "test.md")
        violations = validate_contrast(ast)
        assert len(violations) == 0

    def test_good_contrast(self) -> None:
        # Black on white = 21:1
        ast = parse_design_md("color: #000000; background: #ffffff;", "test.md")
        violations = validate_contrast(ast)
        # Should not have AAA violation (ratio >= 7)
        aaa_violations = [v for v in violations if v.rule_id == RuleId.CONTRAST_RATIO_AAA]
        assert len(aaa_violations) == 0

    def test_bad_contrast_aaa(self) -> None:
        # Gray on white = ~4.5:1 (fails AAA)
        ast = parse_design_md("color: #777777; background: #ffffff;", "test.md")
        violations = validate_contrast(ast)
        aaa_violations = [v for v in violations if v.rule_id == RuleId.CONTRAST_RATIO_AAA]
        assert len(aaa_violations) >= 1

    def test_rgb_colors(self) -> None:
        ast = parse_design_md("color: rgb(0, 0, 0); background: rgb(255, 255, 255);", "test.md")
        violations = validate_contrast(ast)
        aaa_violations = [v for v in violations if v.rule_id == RuleId.CONTRAST_RATIO_AAA]
        assert len(aaa_violations) == 0


class TestValidateReducedMotion:
    """Tests for validate_reduced_motion."""

    def test_no_animation(self) -> None:
        ast = parse_design_md("No animation here", "test.md")
        violations = validate_reduced_motion(ast)
        assert len(violations) == 0

    def test_animation_without_guard(self) -> None:
        ast = parse_design_md("animation: fade 1s;", "test.md")
        violations = validate_reduced_motion(ast)
        assert len(violations) == 1
        assert violations[0].rule_id == RuleId.MISSING_REDUCED_MOTION

    def test_transition_without_guard(self) -> None:
        ast = parse_design_md("transition: all 0.3s;", "test.md")
        violations = validate_reduced_motion(ast)
        assert len(violations) == 1

    def test_keyframes_without_guard(self) -> None:
        ast = parse_design_md("@keyframes fade { from { opacity: 0; } to { opacity: 1; } }", "test.md")
        violations = validate_reduced_motion(ast)
        assert len(violations) == 1

    def test_with_reduced_motion_guard(self) -> None:
        ast = parse_design_md(
            "@media (prefers-reduced-motion: reduce) { .anim { animation: none; } }",
            "test.md"
        )
        violations = validate_reduced_motion(ast)
        # Should not flag because guard exists
        assert len(violations) == 0


class TestValidateSlopGradients:
    """Tests for validate_slop_gradients."""

    def test_no_gradient(self) -> None:
        ast = parse_design_md("No gradient here", "test.md")
        violations = validate_slop_gradients(ast)
        assert len(violations) == 0

    def test_simple_gradient_2_stops(self) -> None:
        ast = parse_design_md("background: linear-gradient(to right, #fff, #000);", "test.md")
        violations = validate_slop_gradients(ast)
        # 2 stops is OK
        assert len(violations) == 0

    def test_gradient_3_stops(self) -> None:
        ast = parse_design_md("background: linear-gradient(to right, #fff, #888, #000);", "test.md")
        violations = validate_slop_gradients(ast)
        assert len(violations) == 1
        assert violations[0].rule_id == RuleId.SLOP_GRADIENT

    def test_gradient_raw_angle(self) -> None:
        ast = parse_design_md("background: linear-gradient(45deg, #fff, #000);", "test.md")
        violations = validate_slop_gradients(ast)
        assert len(violations) == 1
        assert violations[0].rule_id == RuleId.SLOP_GRADIENT


class TestValidateSlopAnimations:
    """Tests for validate_slop_animations."""

    def test_no_animation(self) -> None:
        ast = parse_design_md("No animation", "test.md")
        violations = validate_slop_animations(ast)
        assert len(violations) == 0

    def test_animation_detected(self) -> None:
        ast = parse_design_md("animation: fade 1s;", "test.md")
        violations = validate_slop_animations(ast)
        assert len(violations) == 1
        assert violations[0].rule_id == RuleId.SLOP_ANIMATION

    def test_transition_detected(self) -> None:
        ast = parse_design_md("transition: all 0.3s;", "test.md")
        violations = validate_slop_animations(ast)
        assert len(violations) == 1

    def test_keyframes_detected(self) -> None:
        ast = parse_design_md("@keyframes fade { 0% { opacity: 0; } 100% { opacity: 1; } }", "test.md")
        violations = validate_slop_animations(ast)
        assert len(violations) == 1


class TestValidateSlopTailwind:
    """Tests for validate_slop_tailwind."""

    def test_no_tailwind(self) -> None:
        ast = parse_design_md("No tailwind here", "test.md")
        violations = validate_slop_tailwind(ast)
        assert len(violations) == 0

    def test_tailwind_bg_class(self) -> None:
        ast = parse_design_md("class: bg-blue-500", "test.md")
        violations = validate_slop_tailwind(ast)
        assert len(violations) == 1
        assert violations[0].rule_id == RuleId.SLOP_TAILWIND

    def test_tailwind_text_class(self) -> None:
        ast = parse_design_md("class: text-xl font-bold", "test.md")
        violations = validate_slop_tailwind(ast)
        assert len(violations) >= 1

    def test_tailwind_in_code_block_ignored(self) -> None:
        ast = parse_design_md("```\nclass: bg-blue-500\n```", "test.md")
        violations = validate_slop_tailwind(ast)
        # Should be ignored in code blocks
        assert len(violations) == 0


class TestValidateSlopGeneric:
    """Tests for validate_slop_generic."""

    def test_no_generic(self) -> None:
        ast = parse_design_md("Specific design criteria", "test.md")
        violations = validate_slop_generic(ast)
        assert len(violations) == 0

    def test_modern(self) -> None:
        ast = parse_design_md("Modern design approach", "test.md")
        violations = validate_slop_generic(ast)
        assert len(violations) == 1
        assert violations[0].rule_id == RuleId.SLOP_GENERIC

    def test_clean(self) -> None:
        ast = parse_design_md("Clean and minimal", "test.md")
        violations = validate_slop_generic(ast)
        assert len(violations) >= 1

    def test_multiple_generic(self) -> None:
        ast = parse_design_md("Modern clean minimal sleek", "test.md")
        violations = validate_slop_generic(ast)
        assert len(violations) >= 3


class TestValidateSlopAiMark:
    """Tests for validate_slop_ai_mark."""

    def test_no_ai_mark(self) -> None:
        ast = parse_design_md("Human authored", "test.md")
        violations = validate_slop_ai_mark(ast)
        assert len(violations) == 0

    def test_ai_generated_marker(self) -> None:
        ast = parse_design_md("<!-- AI-GENERATED -->", "test.md")
        violations = validate_slop_ai_mark(ast)
        assert len(violations) == 1
        assert violations[0].rule_id == RuleId.SLOP_AI_MARK

    def test_copilot_marker(self) -> None:
        ast = parse_design_md("<!-- Copilot -->", "test.md")
        violations = validate_slop_ai_mark(ast)
        assert len(violations) == 1

    def test_generated_by_marker(self) -> None:
        ast = parse_design_md("<!-- Generated by AI -->", "test.md")
        violations = validate_slop_ai_mark(ast)
        assert len(violations) == 1


class TestValidateM3eTokens:
    """Tests for validate_m3e_tokens."""

    def test_semantic_token_ok(self) -> None:
        ast = parse_design_md("Use $brand-primary for buttons", "test.md")
        violations = validate_m3e_tokens(ast)
        # brand-primary is semantic
        naming_violations = [v for v in violations if v.rule_id == RuleId.M3E_SEMANTIC_NAMING]
        assert len(naming_violations) == 0

    def test_presentational_token_flagged(self) -> None:
        ast = parse_design_md("Use $color-primary for buttons", "test.md")
        violations = validate_m3e_tokens(ast)
        naming_violations = [v for v in violations if v.rule_id == RuleId.M3E_SEMANTIC_NAMING]
        assert len(naming_violations) == 1

    def test_raw_hex_in_token(self) -> None:
        ast = parse_design_md("$primary = #ff0000", "test.md")
        violations = validate_m3e_tokens(ast)
        hex_violations = [v for v in violations if v.rule_id == RuleId.M3E_NO_RAW_HEX]
        assert len(hex_violations) == 1

    def test_magic_number_px(self) -> None:
        ast = parse_design_md("padding: 16px", "test.md")
        violations = validate_m3e_tokens(ast)
        magic_violations = [v for v in violations if v.rule_id == RuleId.M3E_NO_MAGIC_NUMBERS]
        assert len(magic_violations) == 1

    def test_magic_number_rem(self) -> None:
        ast = parse_design_md("margin: 1.5rem", "test.md")
        violations = validate_m3e_tokens(ast)
        magic_violations = [v for v in violations if v.rule_id == RuleId.M3E_NO_MAGIC_NUMBERS]
        assert len(magic_violations) == 1

    def test_token_reference_not_magic(self) -> None:
        ast = parse_design_md("padding: $spacing-md", "test.md")
        violations = validate_m3e_tokens(ast)
        magic_violations = [v for v in violations if v.rule_id == RuleId.M3E_NO_MAGIC_NUMBERS]
        assert len(magic_violations) == 0


class TestValidateAll:
    """Tests for validate_all (combined)."""

    def test_multiple_violations(self) -> None:
        content = """
        <!-- AI-GENERATED -->
        Modern clean design
        color: #777; background: #fff;
        animation: fade 1s;
        class: bg-blue-500
        $color-primary = #ff0000
        """
        ast = parse_design_md(content, "test.md")
        violations = validate_all(ast)
        # Should catch multiple rule types
        rule_ids = {v.rule_id for v in violations}
        assert RuleId.SLOP_AI_MARK in rule_ids
        assert RuleId.SLOP_GENERIC in rule_ids
        assert RuleId.CONTRAST_RATIO_AAA in rule_ids or RuleId.CONTRAST_RATIO_AA_LARGE in rule_ids
        assert RuleId.SLOP_ANIMATION in rule_ids
        assert RuleId.SLOP_TAILWIND in rule_ids
        assert RuleId.M3E_NO_RAW_HEX in rule_ids


class TestValidateFile:
    """Tests for validate_file (dispatcher)."""

    def test_markdown_file(self) -> None:
        violations = validate_file("# Title\nContent", "test.md")
        assert isinstance(violations, list)

    def test_html_file(self) -> None:
        violations = validate_file("<html><body>Test</body></html>", "test.html")
        assert isinstance(violations, list)

    def test_css_file(self) -> None:
        violations = validate_file("body { color: #000; }", "test.css")
        assert isinstance(violations, list)

    def test_json_file_valid(self) -> None:
        content = '{"tokens": {"brand": {"primary": {"$value": "#ff0000", "$type": "color"}}}}'
        violations = validate_file(content, "tokens.json")
        assert isinstance(violations, list)

    def test_json_file_invalid(self) -> None:
        content = '{"tokens": {invalid}'
        violations = validate_file(content, "tokens.json")
        assert len(violations) == 1
        assert violations[0].rule_id == RuleId.M3E_SEMANTIC_NAMING

    def test_json_file_missing_tokens(self) -> None:
        content = '{"other": "value"}'
        violations = validate_file(content, "tokens.json")
        assert len(violations) == 1
        assert violations[0].rule_id == RuleId.M3E_SEMANTIC_NAMING


# --- Adapter Tests ---

class TestStdlibFileReader:
    """Tests for StdlibFileReader."""

    def test_read_file(self) -> None:
        with tempfile.NamedTemporaryFile(mode="w", suffix=".txt", delete=False) as f:
            f.write("Hello world")
            path = Path(f.name)
        try:
            reader = StdlibFileReader()
            content = reader.read_file(path)
            assert content == "Hello world"
        finally:
            path.unlink()

    def test_read_stdin(self, monkeypatch) -> None:
        reader = StdlibFileReader()
        monkeypatch.setattr("sys.stdin", type("", (), {"read": lambda self: "stdin content"})())
        content = reader.read_stdin()
        assert content == "stdin content"


class TestGlobFileDiscovery:
    """Tests for GlobFileDiscovery."""

    def test_discover_single_file(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            file_path = Path(tmpdir) / "test.md"
            file_path.write_text("content")
            discovery = GlobFileDiscovery()
            files = discovery.discover([Path(tmpdir)], ["*.md"])
            assert len(files) == 1
            assert files[0] == file_path

    def test_discover_recursive(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            subdir = Path(tmpdir) / "sub"
            subdir.mkdir()
            (subdir / "test.md").write_text("content")
            discovery = GlobFileDiscovery()
            files = discovery.discover([Path(tmpdir)], ["*.md"])
            assert len(files) == 1

    def test_discover_multiple_patterns(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            Path(tmpdir, "test.md").write_text("md")
            Path(tmpdir, "test.html").write_text("html")
            Path(tmpdir, "test.css").write_text("css")
            discovery = GlobFileDiscovery()
            files = discovery.discover([Path(tmpdir)], ["*.md", "*.html"])
            assert len(files) == 2

    def test_discover_nonexistent_path(self) -> None:
        discovery = GlobFileDiscovery()
        files = discovery.discover([Path("/nonexistent")], ["*.md"])
        assert files == []


class TestJsonStdoutReporter:
    """Tests for JsonStdoutReporter."""

    def test_report_empty(self, capsys) -> None:
        reporter = JsonStdoutReporter()
        reporter.report([])
        captured = capsys.readouterr()
        assert captured.out == "[]\n"

    def test_report_violations(self, capsys) -> None:
        violations = [
            Violation("test.md", 1, 1, RuleId.CDN_LINK, Severity.ERROR, "Test"),
        ]
        reporter = JsonStdoutReporter()
        reporter.report(violations)
        captured = capsys.readouterr()
        data = json.loads(captured.out)
        assert len(data) == 1
        assert data[0]["rule_id"] == "cdn-link"

    def test_report_pretty(self, capsys) -> None:
        violations = [
            Violation("test.md", 1, 1, RuleId.CDN_LINK, Severity.ERROR, "Test"),
        ]
        reporter = JsonStdoutReporter(pretty=True)
        reporter.report(violations)
        captured = capsys.readouterr()
        # Pretty printed has newlines and indentation
        assert "\n" in captured.out
        assert "  " in captured.out


class TestTeaSkillPackGenerator:
    """Tests for TeaSkillPackGenerator."""

    def test_emit_default_rules(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            out_dir = Path(tmpdir)
            generator = TeaSkillPackGenerator()
            generator.emit([], out_dir)

            assert (out_dir / "skill.yaml").exists()
            assert (out_dir / "rules.md").exists()
            assert (out_dir / "lint.sh").exists()

            # Check skill.yaml content
            skill_yaml = (out_dir / "skill.yaml").read_text()
            assert "name: pc-design-md-lint" in skill_yaml
            assert "cdn-link" in skill_yaml

            # Check lint.sh is executable
            lint_sh = out_dir / "lint.sh"
            assert lint_sh.stat().st_mode & 0o111  # executable bit

    def test_emit_custom_rules(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            out_dir = Path(tmpdir)
            generator = TeaSkillPackGenerator()
            custom_rules = [
                {"id": "custom-rule", "name": "Custom", "description": "Desc", "severity": "error", "categories": ["test"]}
            ]
            generator.emit(custom_rules, out_dir)

            skill_yaml = (out_dir / "skill.yaml").read_text()
            assert "custom-rule" in skill_yaml


# --- CLI Tests ---

class TestLintUseCaseImpl:
    """Tests for LintUseCaseImpl."""

    def test_execute_no_files(self, capsys) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            reader = StdlibFileReader()
            discovery = GlobFileDiscovery()
            reporter = JsonStdoutReporter()
            use_case = LintUseCaseImpl(reader, discovery, reporter)

            exit_code = use_case.execute([Path(tmpdir)], ["*.nonexistent"], False, True)
            assert exit_code == 0
            captured = capsys.readouterr()
            assert captured.out == "[]\n"

    def test_execute_with_violations(self, capsys) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            file_path = Path(tmpdir) / "test.md"
            file_path.write_text("https://cdn.jsdelivr.net/npm/package")

            reader = StdlibFileReader()
            discovery = GlobFileDiscovery()
            reporter = JsonStdoutReporter()
            use_case = LintUseCaseImpl(reader, discovery, reporter)

            exit_code = use_case.execute([Path(tmpdir)], ["*.md"], False, True)
            assert exit_code == 1
            captured = capsys.readouterr()
            data = json.loads(captured.out)
            assert len(data) == 1
            assert data[0]["rule_id"] == "cdn-link"

    def test_execute_fail_on_warn(self, capsys) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            file_path = Path(tmpdir) / "test.md"
            file_path.write_text("Modern design")  # Warning only

            reader = StdlibFileReader()
            discovery = GlobFileDiscovery()
            reporter = JsonStdoutReporter()
            use_case = LintUseCaseImpl(reader, discovery, reporter)

            # Without fail-on-warn
            exit_code = use_case.execute([Path(tmpdir)], ["*.md"], False, True)
            assert exit_code == 0

            # With fail-on-warn
            exit_code = use_case.execute([Path(tmpdir)], ["*.md"], True, True)
            assert exit_code == 1


class TestSkillPackUseCaseImpl:
    """Tests for SkillPackUseCaseImpl."""

    def test_execute(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            out_dir = Path(tmpdir) / "skill"
            generator = TeaSkillPackGenerator()
            use_case = SkillPackUseCaseImpl(generator)

            exit_code = use_case.execute(out_dir)
            assert exit_code == 0
            assert (out_dir / "skill.yaml").exists()


class TestMain:
    """Tests for main CLI entry point."""

    def test_main_help(self, capsys) -> None:
        with pytest.raises(SystemExit) as exc:
            main(["--help"])
        assert exc.value.code == 0

    def test_main_version(self, capsys) -> None:
        with pytest.raises(SystemExit) as exc:
            main(["--version"])
        assert exc.value.code == 0

    def test_main_skill_pack(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            out_dir = Path(tmpdir) / "skill"
            exit_code = main(["--skill-pack", str(out_dir)])
            assert exit_code == 0
            assert (out_dir / "skill.yaml").exists()

    def test_main_lint_current_dir(self, capsys) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            # Change to temp dir
            import os
            old_cwd = os.getcwd()
            os.chdir(tmpdir)
            try:
                Path("test.md").write_text("Hello world")
                exit_code = main(["."])
                assert exit_code == 0
            finally:
                os.chdir(old_cwd)

    def test_main_lint_with_cdn(self, capsys) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            Path(tmpdir, "test.md").write_text("https://cdn.jsdelivr.net/npm/package")
            exit_code = main([tmpdir])
            assert exit_code == 1
            captured = capsys.readouterr()
            data = json.loads(captured.out)
            assert len(data) == 1


# --- Integration Tests ---

class TestIntegration:
    """Integration tests for the full pipeline."""

    def test_full_lint_pipeline(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            # Create test files
            Path(tmpdir, "design.md").write_text("""
# Design Spec

<!-- AI-GENERATED -->
Modern clean design approach.

color: #777777; background: #ffffff;

animation: fade 1s;

.button { class: bg-blue-500; }

$color-primary = #ff0000
""")
            Path(tmpdir, "styles.css").write_text("""
.button {
  color: #000;
  background: #fff;
  transition: all 0.3s;
}
""")
            Path(tmpdir, "tokens.json").write_text("""{
  "tokens": {
    "color": {
      "primary": { "$value": "#ff0000", "$type": "color" }
    }
  }
}""")

            reader = StdlibFileReader()
            discovery = GlobFileDiscovery()
            reporter = JsonStdoutReporter()
            use_case = LintUseCaseImpl(reader, discovery, reporter)

            exit_code = use_case.execute([Path(tmpdir)], ["*.md", "*.css", "*.json"], True, True)

            # Should have violations
            assert exit_code == 1


# --- Edge Cases ---

class TestEdgeCases:
    """Edge case tests."""

    def test_empty_file(self) -> None:
        violations = validate_file("", "empty.md")
        assert violations == []

    def test_file_with_only_newlines(self) -> None:
        violations = validate_file("\n\n\n", "empty.md")
        assert violations == []

    def test_unicode_in_content(self) -> None:
        violations = validate_file("Hello \u2014 world", "test.md")
        assert any(v.rule_id == RuleId.UNICODE_EM_DASH for v in violations)

    def test_very_long_line(self) -> None:
        long_line = "x" * 10000
        violations = validate_file(long_line, "test.md")
        assert isinstance(violations, list)

    def test_json_with_nested_tokens(self) -> None:
        content = """{
  "tokens": {
    "brand": {
      "primary": { "$value": "#ff0000", "$type": "color" },
      "secondary": { "$value": "$brand.primary", "$type": "color" }
    },
    "spacing": {
      "md": { "$value": "16px", "$type": "dimension" }
    }
  }
}"""
        violations = validate_file(content, "tokens.json")
        # Should not flag $brand.primary reference as magic number
        magic_violations = [v for v in violations if v.rule_id == RuleId.M3E_NO_MAGIC_NUMBERS]
        # Only spacing.md has 16px which is a magic number
        assert len(magic_violations) == 1

    def test_css_custom_properties(self) -> None:
        content = """
:root {
  --color-primary: #ff0000;
  --spacing-md: 16px;
}
.button {
  color: var(--color-primary);
  padding: var(--spacing-md);
}
"""
        violations = validate_file(content, "test.css")
        # Should flag raw hex and magic number in CSS custom properties
        hex_violations = [v for v in violations if v.rule_id == RuleId.M3E_NO_RAW_HEX]
        magic_violations = [v for v in violations if v.rule_id == RuleId.M3E_NO_MAGIC_NUMBERS]
        assert len(hex_violations) >= 1
        assert len(magic_violations) >= 1


if __name__ == "__main__":
    pytest.main([__file__, "-v"])