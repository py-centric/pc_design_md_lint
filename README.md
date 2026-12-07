# pc_design_md_lint

PyCentric design.md anti-AI-slop linter - zero-dependency CLI for linting design.md, HTML, CSS, and W3C token JSON files.

## Features

- **Zero runtime dependencies** - Pure Python 3.12+ standard library
- **CDN link detection** - Forbids external CDN references in design specs
- **Unicode dash enforcement** - Catches em-dash (U+2014) and en-dash (U+2013)
- **WCAG AAA contrast validation** - Computes relative luminance for 7:1 (normal) and 4.5:1 (large text)
- **Calm Mode / prefers-reduced-motion** - Ensures animations respect user motion preferences
- **Section 11 anti-AI-slop rules**:
  - `slop-gradient` - Non-semantic gradients (>2 stops, raw angles)
  - `slop-animation` - Animations without reduced-motion guards
  - `slop-tailwind` - Tailwind utility classes in design specs
  - `slop-generic` - Meaningless descriptors ("modern", "clean", "minimal")
  - `slop-ai-mark` - AI-generated content markers
- **M3E Token validation** - Semantic naming, no raw hex, no magic numbers
- **Machine-readable JSON output** - Strict JSON on stdout for CI integration
- **Skill pack generation** - Emits `.tea` skill packs for team distribution

## Installation

```bash
# From source
uv pip install -e .

# Or run directly with uv
uv run pc_design_md_lint --help
```

## Usage

```bash
# Lint current directory (discovers .md, .html, .css, .json)
pc_design_md_lint

# Lint specific files or directories
pc_design_md_lint design.md styles.css tokens.json

# Fail on warnings (not just errors)
pc_design_md_lint --fail-on-warn

# Custom glob patterns
pc_design_md_lint --pattern "*.md" --pattern "*.html" src/

# Generate .tea skill pack
pc_design_md_lint --skill-pack .tea
```

## Output Format

Strict JSON array on stdout:

```json
[
  {
    "file": "design.md",
    "line": 10,
    "column": 5,
    "rule_id": "cdn-link",
    "severity": "error",
    "message": "CDN link detected: https://cdn.jsdelivr.net/npm/package",
    "fix_hint": "Replace CDN link with local asset or approved package reference"
  }
]
```

Exit codes:
- `0` - No violations (or only info)
- `1` - Errors found, or warnings with `--fail-on-warn`

## Rules Reference

| Rule ID | Severity | Description |
|---------|----------|-------------|
| `cdn-link` | error | External CDN references forbidden |
| `unicode-em-dash` | error | Unicode em-dash (U+2014) detected |
| `unicode-en-dash` | error | Unicode en-dash (U+2013) detected |
| `contrast-ratio-aaa` | error | Contrast ratio < 7:1 (WCAG AAA) |
| `contrast-ratio-aa-large` | warning | Contrast ratio < 4.5:1 (WCAG AA large text) |
| `missing-reduced-motion` | warning | Animation without prefers-reduced-motion guard |
| `slop-gradient` | warning | Gradient with >2 stops or raw angle |
| `slop-animation` | warning | Animation/transition without reduced-motion consideration |
| `slop-tailwind` | error | Tailwind utility class in design spec |
| `slop-generic` | warning | Generic descriptor without measurable criteria |
| `slop-ai-mark` | error | AI-generated content marker detected |
| `m3e-semantic-naming` | error | Presentational token name (use semantic) |
| `m3e-no-raw-hex` | error | Raw hex color in token definition |
| `m3e-no-magic-numbers` | warning | Raw pixel/rem/em values (use tokens) |

## Architecture

Hexagonal (ports & adapters):

```
src/pc_design_md_lint/
├── __init__.py      # Package exports
├── domain.py        # Pure domain logic (AST, violations, validators)
├── ports.py         # Port interfaces (abstractions)
├── adapters.py      # Stdlib implementations (FS, glob, JSON, skill pack)
└── cli.py           # CLI driver (argparse, use cases)
```

## Development

```bash
# Install dev dependencies
uv sync --all-extras --dev

# Run linter
uv run ruff check .

# Run tests with coverage
uv run pytest --cov=src --cov-branch --cov-report=term-missing --cov-fail-under=90

# Run specific test
uv run pytest tests/test_pc_design_md_lint.py::TestValidateCdnLinks -v
```

## License

MIT - see [LICENSE](LICENSE).