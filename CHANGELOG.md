# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [1.0.0] - 2026-12-10

### Fixed
- Resolved all type checker (ty) errors - fixed int/float assignment in srgb_to_linear
- Fixed all complexity violations (ruff C901, radon, xenon) by refactoring complex functions:
  - Split `_validate_token_object` (was C/19) into `_is_presentational_key`, `_check_token_value`, and main function
  - Split `validate_m3e_tokens` (was C/13) into `_check_token_name`, `_check_line_for_hex`, `_check_line_for_magic_numbers`, `_check_line_for_css_vars`
  - Split `validate_contrast` (was B/10) into `_find_color_pairs_in_line`, `_create_contrast_violations`
  - Split `validate_file` (was B/10) into `_validate_design_md_like`, `_validate_css`, `_validate_json`
  - Split `LintUseCaseImpl.execute` (was C/11) into `_get_default_patterns`, `_discover_files`, `_lint_file`, `_collect_violations`, `_determine_exit_code`
  - Split `GlobFileDiscovery.discover` (was B/10) into `_maybe_add_file`, `_matches_patterns`

### Changed
- Bumped version to 1.0.0 for GA release
- Extracted module-level constants for token validation patterns

### Compliance
- Zero ruff C901 complexity violations
- Zero radon cyclomatic complexity violations (max B/9)
- Zero xenon complexity violations
- Zero ty type errors
- Zero bandit security issues
- Zero gitleaks secrets
- Zero Unicode em-dash/en-dash violations