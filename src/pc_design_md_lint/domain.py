"""Core domain logic for pc_design_md_lint.

Contains AST node definitions, violation types, and pure validation functions.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from enum import Enum
from typing import Any


class Severity(Enum):
    """Violation severity levels."""

    ERROR = "error"
    WARNING = "warning"
    INFO = "info"


class RuleId(Enum):
    """Rule identifiers for all linting rules."""

    # CDN links
    CDN_LINK = "cdn-link"

    # Google SDK / API-key residuals (sovereign egress)
    GOOGLE_SDK_RESIDUAL = "google-sdk-residual"

    # Unicode dashes
    UNICODE_EM_DASH = "unicode-em-dash"
    UNICODE_EN_DASH = "unicode-en-dash"

    # WCAG AAA contrast
    CONTRAST_RATIO_AAA = "contrast-ratio-aaa"
    CONTRAST_RATIO_AA_LARGE = "contrast-ratio-aa-large"

    # Calm Mode / prefers-reduced-motion
    MISSING_REDUCED_MOTION = "missing-reduced-motion"

    # Section 11 anti-AI-slop patterns
    SLOP_GRADIENT = "slop-gradient"
    SLOP_ANIMATION = "slop-animation"
    SLOP_TAILWIND = "slop-tailwind"
    SLOP_GENERIC = "slop-generic"
    SLOP_AI_MARK = "slop-ai-mark"

    # M3E Token naming
    M3E_SEMANTIC_NAMING = "m3e-semantic-naming"
    M3E_NO_RAW_HEX = "m3e-no-raw-hex"
    M3E_NO_MAGIC_NUMBERS = "m3e-no-magic-numbers"


@dataclass(frozen=True)
class SourceSpan:
    """Source code location span."""

    file: str
    line: int
    column: int
    length: int = 1


@dataclass(frozen=True)
class Violation:
    """A single linting violation."""

    file: str
    line: int
    column: int
    rule_id: RuleId
    severity: Severity
    message: str
    fix_hint: str | None = None

    def to_dict(self) -> dict[str, Any]:
        """Convert to dictionary for JSON serialization."""
        return {
            "file": self.file,
            "line": self.line,
            "column": self.column,
            "rule_id": self.rule_id.value,
            "severity": self.severity.value,
            "message": self.message,
            "fix_hint": self.fix_hint,
        }


@dataclass
class AstNode:
    """Base AST node."""

    type: str
    content: str
    span: SourceSpan
    children: list[AstNode] = field(default_factory=list)
    attributes: dict[str, str] = field(default_factory=dict)


@dataclass
class DesignMdAst:
    """Parsed design.md AST with source tracking."""

    root: AstNode
    source: str
    file_path: str


# --- Regex patterns for detection ---

CDN_PATTERN = re.compile(
    r"https?://(?:cdn\.|cdnjs\.|unpkg\.|jsdelivr\.|ajax\.googleapis\.|fonts\.googleapis\.|"
    r"fonts\.gstatic\.|(?:www\.)?googletagmanager\.|(?:www\.)?google-analytics\.|"
    r"generativelanguage\.googleapis\.)",
    re.IGNORECASE,
)

# Banned Google SDK / API-key residual tokens (P0-7 sovereign egress).
# Only these explicit tokens are matched. Geometry/graph identifiers such as
# `vertex` or `vertices` are NOT banned tokens, and the word boundaries /
# lookarounds below prevent partial-identifier false positives, so legitimate
# geometry code never triggers this rule.
GOOGLE_SDK_RESIDUAL_PATTERN = re.compile(
    r"@google/genai(?![\w-])"
    r"|@vis\.gl/react-google-maps(?![\w-])"
    r"|@types/google\.maps(?![\w-])"
    r"|\bgtag\s*\("
    r"|(?<![A-Za-z0-9])VITE_GOOGLE_MAPS_API_KEY\b"
    r"|(?<![A-Za-z0-9])GEMINI_API_KEY\b"
    r"|\bGeminiChatProvider\b"
    r"|\bGeminiEmbeddingProvider\b",
    re.IGNORECASE,
)

EM_DASH_PATTERN = re.compile(r"\u2014")
EN_DASH_PATTERN = re.compile(r"\u2013")

# WCAG AAA contrast: 7:1 for normal text, 4.5:1 for large text (18pt+ or 14pt+ bold)
# Using relative luminance formula per WCAG 2.1
HEX_COLOR_PATTERN = re.compile(r"#([0-9a-fA-F]{3,8})\b")
RGB_COLOR_PATTERN = re.compile(r"rgb\((\d+),\s*(\d+),\s*(\d+)\)", re.IGNORECASE)
RGBA_COLOR_PATTERN = re.compile(r"rgba\((\d+),\s*(\d+),\s*(\d+),\s*[\d.]+\)", re.IGNORECASE)
HSL_COLOR_PATTERN = re.compile(r"hsl\((\d+),\s*(\d+)%,\s*(\d+)%\)", re.IGNORECASE)

# prefers-reduced-motion detection
PREFERS_REDUCED_MOTION_PATTERN = re.compile(
    r"@media\s*\(prefers-reduced-motion:\s*reduce\)",
    re.IGNORECASE,
)

ANIMATION_PATTERN = re.compile(
    r"\b(?:animation|transition)\s*:",
    re.IGNORECASE,
)

KEYFRAMES_PATTERN = re.compile(r"@keyframes\s+\w+", re.IGNORECASE)

# Section 11 anti-slop patterns
GRADIENT_PATTERN = re.compile(
    r"linear-gradient\s*\([^)]*\)",
    re.IGNORECASE,
)

GRADIENT_STOPS_PATTERN = re.compile(r"linear-gradient\s*\(([^)]*)\)", re.IGNORECASE)

TAILWIND_CLASS_PATTERN = re.compile(
    r"\b(?:bg|text|border|p[xy]?-|m[xy]?-|flex|grid|gap|rounded|shadow|hover:|focus:|dark:|md:|lg:|xl:)[\w-]+",
    re.IGNORECASE,
)

GENERIC_TERMS_PATTERN = re.compile(
    r"\b(?:modern|clean|minimal|sleek|beautiful|stunning|gorgeous|elegant|"
    r"professional|premium|luxury|cutting-edge|state-of-the-art|next-gen|"
    r"revolutionary|game-changing|innovative|seamless|intuitive|delightful)\b",
    re.IGNORECASE,
)

AI_MARK_PATTERN = re.compile(
    r"<!--\s*AI-GENERATED\s*-->|<!--\s*Copilot\s*-->|<!--\s*Generated by\s+",
    re.IGNORECASE,
)

# M3E Token patterns
M3E_TOKEN_REF_PATTERN = re.compile(r"\$(\w+(?:-\w+)*)")
M3E_HEX_IN_TOKEN_PATTERN = re.compile(r"\$[^$]*#[0-9a-fA-F]{3,8}")


# --- Pure validation functions ---

def parse_design_md(content: str, file_path: str) -> DesignMdAst:
    """Parse design.md content into an AST with source spans.

    Simple line-based parser for markdown-like content.
    """
    lines = content.splitlines(keepends=True)
    root = AstNode(
        type="document",
        content=content,
        span=SourceSpan(file=file_path, line=1, column=1, length=len(content)),
    )

    current_line = 1
    char_offset = 0

    for line in lines:
        line_len = len(line)
        line_node = AstNode(
            type="line",
            content=line.rstrip("\n"),
            span=SourceSpan(file=file_path, line=current_line, column=1, length=line_len),
            attributes={"raw": line},
        )
        root.children.append(line_node)
        char_offset += line_len
        current_line += 1

    return DesignMdAst(root=root, source=content, file_path=file_path)


def _find_all_matches(pattern: re.Pattern, text: str, base_line: int, base_col: int) -> list[SourceSpan]:
    """Find all regex matches and return their source spans."""
    spans = []
    for match in pattern.finditer(text):
        start = match.start()
        end = match.end()
        # Calculate line and column from base
        lines_before = text[:start].count("\n")
        line = base_line + lines_before
        if lines_before == 0:
            col = base_col + start
        else:
            last_newline = text.rfind("\n", 0, start)
            col = start - last_newline
        spans.append(SourceSpan(
            file="",  # Will be filled by caller
            line=line,
            column=col,
            length=end - start,
        ))
    return spans


def validate_cdn_links(ast: DesignMdAst) -> list[Violation]:
    """Check for CDN links in design.md."""
    violations = []
    for line_node in ast.root.children:
        line_content = line_node.content
        for match in CDN_PATTERN.finditer(line_content):
            start = match.start()
            violations.append(Violation(
                file=ast.file_path,
                line=line_node.span.line,
                column=line_node.span.column + start + 1,
                rule_id=RuleId.CDN_LINK,
                severity=Severity.ERROR,
                message=f"CDN link detected: {match.group()}",
                fix_hint="Replace CDN link with local asset or approved package reference",
            ))
    return violations


def validate_google_residuals(ast: DesignMdAst) -> list[Violation]:
    """Check for banned Google SDK / API-key residual tokens.

    Detects leftover Google SDK package references and API-key identifiers
    (e.g. ``@google/genai``, ``gtag(``, ``GEMINI_API_KEY``). Geometry/graph
    identifiers named ``vertex`` or ``vertices`` are never flagged: they are
    not banned tokens and the pattern's boundaries avoid partial matches.
    """
    violations = []
    for line_node in ast.root.children:
        line_content = line_node.content
        for match in GOOGLE_SDK_RESIDUAL_PATTERN.finditer(line_content):
            start = match.start()
            violations.append(Violation(
                file=ast.file_path,
                line=line_node.span.line,
                column=line_node.span.column + start + 1,
                rule_id=RuleId.GOOGLE_SDK_RESIDUAL,
                severity=Severity.ERROR,
                message=f"Banned Google SDK/API-key residual detected: {match.group()}",
                fix_hint="Remove Google SDK dependency or API-key reference; use sovereign/local alternatives",
            ))
    return violations


def validate_unicode_dashes(ast: DesignMdAst) -> list[Violation]:
    """Check for Unicode em-dash (U+2014) and en-dash (U+2013)."""
    violations = []
    for line_node in ast.root.children:
        line_content = line_node.content

        for match in EM_DASH_PATTERN.finditer(line_content):
            start = match.start()
            violations.append(Violation(
                file=ast.file_path,
                line=line_node.span.line,
                column=line_node.span.column + start + 1,
                rule_id=RuleId.UNICODE_EM_DASH,
                severity=Severity.ERROR,
                message="Unicode em-dash (U+2014) detected",
                fix_hint="Replace with -- or - (ASCII)",
            ))

        for match in EN_DASH_PATTERN.finditer(line_content):
            start = match.start()
            violations.append(Violation(
                file=ast.file_path,
                line=line_node.span.line,
                column=line_node.span.column + start + 1,
                rule_id=RuleId.UNICODE_EN_DASH,
                severity=Severity.ERROR,
                message="Unicode en-dash (U+2013) detected",
                fix_hint="Replace with - or - (ASCII)",
            ))
    return violations


def _hex_to_rgb(hex_str: str) -> tuple[int, int, int]:
    """Convert hex color to RGB tuple."""
    hex_str = hex_str.lstrip("#")
    if len(hex_str) == 3 or len(hex_str) == 4:
        hex_str = "".join(c * 2 for c in hex_str)
    elif len(hex_str) == 8:
        # Handle 8-digit hex (with alpha) - ignore alpha for contrast
        hex_str = hex_str[:6]
    r = int(hex_str[0:2], 16)
    g = int(hex_str[2:4], 16)
    b = int(hex_str[4:6], 16)
    return (r, g, b)


def _rgb_to_luminance(r: int, g: int, b: int) -> float:
    """Calculate relative luminance per WCAG 2.1."""
    def srgb_to_linear(c: int) -> float:
        c_norm = c / 255.0
        if c_norm <= 0.03928:
            return c_norm / 12.92
        return ((c_norm + 0.055) / 1.055) ** 2.4

    r_lin = srgb_to_linear(r)
    g_lin = srgb_to_linear(g)
    b_lin = srgb_to_linear(b)

    return 0.2126 * r_lin + 0.7152 * g_lin + 0.0722 * b_lin


def _contrast_ratio(l1: float, l2: float) -> float:
    """Calculate contrast ratio between two luminance values."""
    lighter = max(l1, l2)
    darker = min(l1, l2)
    return (lighter + 0.05) / (darker + 0.05)


def _extract_colors_from_line(line: str) -> list[tuple[str, SourceSpan]]:
    """Extract all color values from a line with their spans."""
    colors = []
    for match in HEX_COLOR_PATTERN.finditer(line):
        colors.append((match.group(), SourceSpan(file="", line=0, column=match.start() + 1, length=len(match.group()))))
    for match in RGB_COLOR_PATTERN.finditer(line):
        colors.append((f"rgb({match.group(1)},{match.group(2)},{match.group(3)})",
                       SourceSpan(file="", line=0, column=match.start() + 1, length=len(match.group()))))
    for match in RGBA_COLOR_PATTERN.finditer(line):
        colors.append((f"rgba({match.group(1)},{match.group(2)},{match.group(3)})",
                       SourceSpan(file="", line=0, column=match.start() + 1, length=len(match.group()))))
    return colors


def _parse_color(color_str: str) -> tuple[int, int, int] | None:
    """Parse a color string to RGB."""
    color_str = color_str.strip()
    if color_str.startswith("#"):
        try:
            return _hex_to_rgb(color_str)
        except ValueError:
            return None
    elif color_str.startswith("rgb("):
        try:
            parts = color_str[4:-1].split(",")
            return (int(parts[0].strip()), int(parts[1].strip()), int(parts[2].strip()))
        except (ValueError, IndexError):
            return None
    elif color_str.startswith("rgba("):
        try:
            parts = color_str[5:-1].split(",")
            return (int(parts[0].strip()), int(parts[1].strip()), int(parts[2].strip()))
        except (ValueError, IndexError):
            return None
    return None


def _find_color_pairs_in_line(line: str, line_node: AstNode) -> list[tuple[tuple[int, int, int], tuple[int, int, int], int, int]]:
    """Find color pairs in a line. Returns list of (fg_rgb, bg_rgb, fg_col, bg_col)."""
    color_matches = list(HEX_COLOR_PATTERN.finditer(line))
    rgb_matches = list(RGB_COLOR_PATTERN.finditer(line))
    rgba_matches = list(RGBA_COLOR_PATTERN.finditer(line))

    all_matches = color_matches + rgb_matches + rgba_matches
    pairs = []
    if len(all_matches) >= 2:
        fg_str = all_matches[0].group()
        bg_str = all_matches[1].group()
        fg_rgb = _parse_color(fg_str)
        bg_rgb = _parse_color(bg_str)
        if fg_rgb and bg_rgb:
            pairs.append((fg_rgb, bg_rgb, all_matches[0].start(), all_matches[1].start()))
    return pairs


def _create_contrast_violations(
    fg_rgb: tuple[int, int, int],
    bg_rgb: tuple[int, int, int],
    line_node: AstNode,
    fg_col: int,
    ast: DesignMdAst,
) -> list[Violation]:
    """Create contrast violations for a color pair."""
    violations = []
    fg_lum = _rgb_to_luminance(*fg_rgb)
    bg_lum = _rgb_to_luminance(*bg_rgb)
    ratio = _contrast_ratio(fg_lum, bg_lum)

    # Check AAA (7:1) and AA large (4.5:1)
    if ratio < 7.0:
        violations.append(Violation(
            file=ast.file_path,
            line=line_node.span.line,
            column=line_node.span.column + fg_col + 1,
            rule_id=RuleId.CONTRAST_RATIO_AAA,
            severity=Severity.ERROR,
            message=f"Contrast ratio {ratio:.2f}:1 fails WCAG AAA (requires 7:1)",
            fix_hint="Increase contrast between foreground and background colors",
        ))
    elif ratio < 4.5:
        violations.append(Violation(
            file=ast.file_path,
            line=line_node.span.line,
            column=line_node.span.column + fg_col + 1,
            rule_id=RuleId.CONTRAST_RATIO_AA_LARGE,
            severity=Severity.WARNING,
            message=f"Contrast ratio {ratio:.2f}:1 fails WCAG AA for large text (requires 4.5:1)",
            fix_hint="Increase contrast for large text compliance",
        ))
    return violations


def validate_contrast(ast: DesignMdAst) -> list[Violation]:
    """Check WCAG AAA contrast ratios (7:1 normal, 4.5:1 large)."""
    violations = []

    for line_node in ast.root.children:
        line = line_node.content
        if "color:" in line and "background" in line:
            pairs = _find_color_pairs_in_line(line, line_node)
            for fg_rgb, bg_rgb, fg_col, _ in pairs:
                violations.extend(_create_contrast_violations(fg_rgb, bg_rgb, line_node, fg_col, ast))

    return violations


def validate_reduced_motion(ast: DesignMdAst) -> list[Violation]:
    """Check for prefers-reduced-motion Calm Mode compliance."""
    violations = []
    has_reduced_motion = False

    # First pass: check for @media (prefers-reduced-motion: reduce)
    for line_node in ast.root.children:
        if PREFERS_REDUCED_MOTION_PATTERN.search(line_node.content):
            has_reduced_motion = True
            break

    # Second pass: check for animations/transitions without reduced-motion guard
    if not has_reduced_motion:
        for line_node in ast.root.children:
            line = line_node.content
            if ANIMATION_PATTERN.search(line) or KEYFRAMES_PATTERN.search(line):
                # Check if this line is inside a prefers-reduced-motion block
                # (simplified: just flag if no guard found anywhere)
                violations.append(Violation(
                    file=ast.file_path,
                    line=line_node.span.line,
                    column=line_node.span.column + 1,
                    rule_id=RuleId.MISSING_REDUCED_MOTION,
                    severity=Severity.WARNING,
                    message="Animation/transition without prefers-reduced-motion guard",
                    fix_hint="Wrap animations in @media (prefers-reduced-motion: no-preference) or provide reduced variant",
                ))
    return violations


def _count_gradient_stops(gradient: str) -> int:
    """Count color stops in a gradient."""
    # Simple count: split by comma, filter color-like tokens
    stops = 0
    parts = gradient.split(",")
    for part in parts:
        part = part.strip()
        if part.startswith(("#", "rgb", "hsl")) or re.match(r"^\w+$", part):
            stops += 1
    return stops


def validate_slop_gradients(ast: DesignMdAst) -> list[Violation]:
    """Detect slop gradients: >2 stops or non-semantic angles."""
    violations = []
    for line_node in ast.root.children:
        for match in GRADIENT_PATTERN.finditer(line_node.content):
            gradient = match.group()
            stops = _count_gradient_stops(gradient)

            # Check for non-semantic angles (e.g., "45deg", "to right" without semantic meaning)
            has_angle = bool(re.search(r"\b\d+deg\b", gradient))
            has_direction = bool(re.search(r"\bto\s+(top|bottom|left|right|center)\b", gradient))

            if stops > 2:
                violations.append(Violation(
                    file=ast.file_path,
                    line=line_node.span.line,
                    column=line_node.span.column + match.start() + 1,
                    rule_id=RuleId.SLOP_GRADIENT,
                    severity=Severity.WARNING,
                    message=f"Gradient has {stops} stops (max 2 for semantic gradients)",
                    fix_hint="Reduce to 2 semantic color stops or use design token references",
                ))
            elif has_angle and not has_direction:
                violations.append(Violation(
                    file=ast.file_path,
                    line=line_node.span.line,
                    column=line_node.span.column + match.start() + 1,
                    rule_id=RuleId.SLOP_GRADIENT,
                    severity=Severity.WARNING,
                    message="Gradient uses raw angle without semantic direction",
                    fix_hint="Use semantic direction (to top, to bottom) or design token",
                ))
    return violations


def validate_slop_animations(ast: DesignMdAst) -> list[Violation]:
    """Detect slop animations: animation/transition without prefers-reduced-motion."""
    violations = []
    for line_node in ast.root.children:
        line = line_node.content
        if ANIMATION_PATTERN.search(line) or KEYFRAMES_PATTERN.search(line):
            # Check context for prefers-reduced-motion
            # Simplified: just flag all animations
            violations.append(Violation(
                file=ast.file_path,
                line=line_node.span.line,
                column=line_node.span.column + 1,
                rule_id=RuleId.SLOP_ANIMATION,
                severity=Severity.WARNING,
                message="Animation/transition detected without reduced-motion consideration",
                fix_hint="Add @media (prefers-reduced-motion: reduce) guard or use design token for motion",
            ))
    return violations


def validate_slop_tailwind(ast: DesignMdAst) -> list[Violation]:
    """Detect Tailwind utility classes in design.md (spec owns tokens, not utility soup)."""
    violations = []
    in_code_block = False
    for line_node in ast.root.children:
        line = line_node.content
        # Track code block state
        if line.strip().startswith("```") or line.strip().startswith("~~~"):
            in_code_block = not in_code_block
            continue

        if in_code_block:
            continue

        for match in TAILWIND_CLASS_PATTERN.finditer(line):
            matched = match.group()
            violations.append(Violation(
                file=ast.file_path,
                line=line_node.span.line,
                column=line_node.span.column + match.start() + 1,
                rule_id=RuleId.SLOP_TAILWIND,
                severity=Severity.ERROR,
                message=f"Tailwind utility class in design spec: {matched}",
                fix_hint="Replace with semantic design token reference (e.g., $color-primary)",
            ))
    return violations


def validate_slop_generic(ast: DesignMdAst) -> list[Violation]:
    """Detect generic meaningless descriptors without measurable criteria."""
    violations = []
    for line_node in ast.root.children:
        for match in GENERIC_TERMS_PATTERN.finditer(line_node.content):
            violations.append(Violation(
                file=ast.file_path,
                line=line_node.span.line,
                column=line_node.span.column + match.start() + 1,
                rule_id=RuleId.SLOP_GENERIC,
                severity=Severity.WARNING,
                message=f"Generic descriptor without measurable criteria: {match.group()}",
                fix_hint="Replace with specific, measurable design criteria or token reference",
            ))
    return violations


def validate_slop_ai_mark(ast: DesignMdAst) -> list[Violation]:
    """Detect AI-generated markers."""
    violations = []
    for line_node in ast.root.children:
        for match in AI_MARK_PATTERN.finditer(line_node.content):
            violations.append(Violation(
                file=ast.file_path,
                line=line_node.span.line,
                column=line_node.span.column + match.start() + 1,
                rule_id=RuleId.SLOP_AI_MARK,
                severity=Severity.ERROR,
                message="AI-generated content marker detected",
                fix_hint="Remove AI markers; design specs must be human-authored and reviewed",
            ))
    return violations


# --- Module-level constants for validate_m3e_tokens ---
_M3E_TOKEN_PREFIXES = (
    "color-", "bg-", "text-", "border-", "size-", "width-", "height-",
    "font-", "spacing-", "margin-", "padding-", "shadow-", "radius-",
)
_M3E_TOKEN_EXACT = {
    "primary", "secondary", "success", "error", "warning", "info",
    "red", "blue", "green", "yellow", "gray", "grey", "black", "white",
    "sm", "md", "lg", "xl", "xs", "xxl",
}
_CSS_VAR_HEX_PATTERN = re.compile(r"--[\w-]+\s*:\s*#[0-9a-fA-F]{3,8}\b")
_CSS_VAR_MAGIC_PATTERN = re.compile(r"--[\w-]+\s*:\s*\d+(?:px|rem|em|%)\b")
_MAGIC_NUMBER_PATTERN_2 = re.compile(r"\b\d+(?:px|rem|em|%)\b")


def _check_token_name(token_name: str) -> bool:
    """Check if a token name is presentational. Returns True if presentational."""
    token_lower = token_name.lower()
    if any(token_lower.startswith(p) for p in _M3E_TOKEN_PREFIXES):
        return True
    if "-" not in token_name and token_lower in _M3E_TOKEN_EXACT:
        return True
    return False


def _check_line_for_hex(line: str, line_node: AstNode, ast: DesignMdAst, violations: list[Violation]) -> None:
    """Check a line for raw hex in token definitions."""
    for match in M3E_HEX_IN_TOKEN_PATTERN.finditer(line):
        violations.append(Violation(
            file=ast.file_path,
            line=line_node.span.line,
            column=line_node.span.column + match.start() + 1,
            rule_id=RuleId.M3E_NO_RAW_HEX,
            severity=Severity.ERROR,
            message="Raw hex color in token definition",
            fix_hint="Define colors in token registry with semantic names, reference via $token",
        ))


def _check_line_for_magic_numbers(line: str, line_node: AstNode, ast: DesignMdAst, violations: list[Violation]) -> None:
    """Check a line for magic numbers."""
    for match in _MAGIC_NUMBER_PATTERN_2.finditer(line):
        # Skip if it's in a token reference
        if match.start() > 0 and line[match.start() - 1] == "$":
            continue
        violations.append(Violation(
            file=ast.file_path,
            line=line_node.span.line,
            column=line_node.span.column + match.start() + 1,
            rule_id=RuleId.M3E_NO_MAGIC_NUMBERS,
            severity=Severity.WARNING,
            message=f"Magic number detected: {match.group()}",
            fix_hint="Replace with design token reference (e.g., $spacing-md)",
        ))


def _check_line_for_css_vars(line: str, line_node: AstNode, ast: DesignMdAst, violations: list[Violation]) -> None:
    """Check a line for CSS custom properties with raw hex or magic numbers."""
    for match in _CSS_VAR_HEX_PATTERN.finditer(line):
        violations.append(Violation(
            file=ast.file_path,
            line=line_node.span.line,
            column=line_node.span.column + match.start() + 1,
            rule_id=RuleId.M3E_NO_RAW_HEX,
            severity=Severity.ERROR,
            message=f"Raw hex color in CSS custom property: {match.group()}",
            fix_hint="Use design token references instead of raw hex",
        ))
    for match in _CSS_VAR_MAGIC_PATTERN.finditer(line):
        violations.append(Violation(
            file=ast.file_path,
            line=line_node.span.line,
            column=line_node.span.column + match.start() + 1,
            rule_id=RuleId.M3E_NO_MAGIC_NUMBERS,
            severity=Severity.WARNING,
            message=f"Magic number in CSS custom property: {match.group()}",
            fix_hint="Use design token references instead of raw values",
        ))


def validate_m3e_tokens(ast: DesignMdAst) -> list[Violation]:
    """Validate M3E token naming: semantic vs presentational, no raw hex, no magic numbers."""
    violations = []
    for line_node in ast.root.children:
        line = line_node.content

        # Check token references
        for match in M3E_TOKEN_REF_PATTERN.finditer(line):
            token_name = match.group(1)
            if _check_token_name(token_name):
                violations.append(Violation(
                    file=ast.file_path,
                    line=line_node.span.line,
                    column=line_node.span.column + match.start() + 1,
                    rule_id=RuleId.M3E_SEMANTIC_NAMING,
                    severity=Severity.ERROR,
                    message=f"Presentational token name: ${token_name}",
                    fix_hint="Use semantic naming: $brand-primary, $spacing-md, $typography-heading",
                ))

        _check_line_for_hex(line, line_node, ast, violations)
        _check_line_for_magic_numbers(line, line_node, ast, violations)
        _check_line_for_css_vars(line, line_node, ast, violations)

    return violations


# --- Master validation function ---

def validate_all(ast: DesignMdAst) -> list[Violation]:
    """Run all validators and return combined violations."""
    all_violations = []
    all_violations.extend(validate_cdn_links(ast))
    all_violations.extend(validate_google_residuals(ast))
    all_violations.extend(validate_unicode_dashes(ast))
    all_violations.extend(validate_contrast(ast))
    all_violations.extend(validate_reduced_motion(ast))
    all_violations.extend(validate_slop_gradients(ast))
    all_violations.extend(validate_slop_animations(ast))
    all_violations.extend(validate_slop_tailwind(ast))
    all_violations.extend(validate_slop_generic(ast))
    all_violations.extend(validate_slop_ai_mark(ast))
    all_violations.extend(validate_m3e_tokens(ast))
    return all_violations


def _validate_design_md_like(content: str, file_path: str) -> list[Violation]:
    """Validate design.md-like content (md, html, htm)."""
    ast = parse_design_md(content, file_path)
    return validate_all(ast)


def _validate_css(content: str, file_path: str) -> list[Violation]:
    """Validate CSS content with subset of validators."""
    ast = parse_design_md(content, file_path)
    violations = []
    violations.extend(validate_cdn_links(ast))
    violations.extend(validate_google_residuals(ast))
    violations.extend(validate_unicode_dashes(ast))
    violations.extend(validate_contrast(ast))
    violations.extend(validate_reduced_motion(ast))
    violations.extend(validate_slop_gradients(ast))
    violations.extend(validate_slop_animations(ast))
    violations.extend(validate_m3e_tokens(ast))
    return violations


def _validate_json(content: str, file_path: str) -> list[Violation]:
    """Validate W3C token JSON."""
    try:
        data = json.loads(content)
        violations = []
        # Basic structure validation
        if "tokens" not in data and "$tokens" not in data:
            violations.append(Violation(
                file=file_path,
                line=1,
                column=1,
                rule_id=RuleId.M3E_SEMANTIC_NAMING,
                severity=Severity.ERROR,
                message="W3C token JSON missing 'tokens' or '$tokens' root",
                fix_hint="Add tokens root object per W3C Design Tokens spec",
            ))
        # Validate token names in JSON
        tokens = data.get("tokens", data.get("$tokens", {}))
        _validate_token_object(tokens, file_path, violations)
        return violations
    except json.JSONDecodeError as e:
        return [Violation(
            file=file_path,
            line=e.lineno or 1,
            column=e.colno or 1,
            rule_id=RuleId.M3E_SEMANTIC_NAMING,
            severity=Severity.ERROR,
            message=f"Invalid JSON: {e.msg}",
            fix_hint="Fix JSON syntax error",
        )]


def validate_file(content: str, file_path: str) -> list[Violation]:
    """Validate a single file based on its extension."""
    ext = file_path.lower().split(".")[-1]

    if ext in ("md", "markdown", "html", "htm"):
        return _validate_design_md_like(content, file_path)
    elif ext == "css":
        return _validate_css(content, file_path)
    elif ext == "json":
        return _validate_json(content, file_path)
    else:
        # Default: treat as design.md
        return _validate_design_md_like(content, file_path)


# --- Module-level constants for _validate_token_object ---
_PRESENTATIONAL_PREFIXES = (
    "color-", "bg-", "text-", "border-", "size-", "width-", "height-",
    "font-", "spacing-", "margin-", "padding-", "shadow-", "radius-",
)
_PRESENTATIONAL_EXACT = {
    "primary", "secondary", "success", "error", "warning", "info",
    "red", "blue", "green", "yellow", "gray", "grey", "black", "white",
}
_MAGIC_NUMBER_PATTERN = re.compile(r"\b\d+(?:px|rem|em|%)\b")


def _is_presentational_key(key: str) -> bool:
    """Check if a token key uses presentational naming."""
    key_lower = key.lower()
    if any(key_lower.startswith(p) for p in _PRESENTATIONAL_PREFIXES):
        return True
    if "-" not in key and key_lower in _PRESENTATIONAL_EXACT:
        return True
    return False


def _check_token_value(file_path: str, path: str, value: str, violations: list[Violation]) -> None:
    """Check a token value for raw hex and magic numbers."""
    if HEX_COLOR_PATTERN.search(value):
        violations.append(Violation(
            file=file_path,
            line=1,
            column=1,
            rule_id=RuleId.M3E_NO_RAW_HEX,
            severity=Severity.ERROR,
            message=f"Raw hex color in token value: {path} = {value}",
            fix_hint="Reference other tokens or use semantic color definitions",
        ))
    if _MAGIC_NUMBER_PATTERN.search(value):
        violations.append(Violation(
            file=file_path,
            line=1,
            column=1,
            rule_id=RuleId.M3E_NO_MAGIC_NUMBERS,
            severity=Severity.WARNING,
            message=f"Magic number in token value: {path} = {value}",
            fix_hint="Replace with token reference",
        ))


def _validate_token_object(obj: Any, file_path: str, violations: list[Violation], path: str = "") -> None:
    """Recursively validate token object for M3E compliance."""
    if not isinstance(obj, dict):
        return

    for key, value in obj.items():
        new_path = f"{path}.{key}" if path else key

        # Check key naming
        if _is_presentational_key(key):
            violations.append(Violation(
                file=file_path,
                line=1,
                column=1,
                rule_id=RuleId.M3E_SEMANTIC_NAMING,
                severity=Severity.ERROR,
                message=f"Presentational token name in JSON: {new_path}",
                fix_hint="Use semantic naming per M3E: brand-primary, spacing-md, typography-heading",
            ))

        # Check value based on type
        if isinstance(value, str):
            _check_token_value(file_path, new_path, value, violations)
        elif isinstance(value, dict):
            if "$value" in value:
                # W3C token format: { $value: "...", $type: "color" }
                val = value.get("$value", "")
                if isinstance(val, str):
                    _check_token_value(file_path, new_path, val, violations)
            else:
                # Recurse into nested object
                _validate_token_object(value, file_path, violations, new_path)