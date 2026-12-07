"""Port interfaces for pc_design_md_lint (Hexagonal Architecture).

Defines driver and driven ports for the application.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from pathlib import Path
from typing import Any

from .domain import Violation


class ReporterPort(ABC):
    """Driven port for reporting violations."""

    @abstractmethod
    def report(self, violations: list[Violation]) -> None:
        """Report violations to output destination.

        Args:
            violations: List of violations to report.
        """
        ...


class FileReaderPort(ABC):
    """Driven port for reading files."""

    @abstractmethod
    def read_file(self, path: Path) -> str:
        """Read file content as string.

        Args:
            path: Path to file.

        Returns:
            File content as string.

        Raises:
            OSError: If file cannot be read.
        """
        ...

    @abstractmethod
    def read_stdin(self) -> str:
        """Read from standard input.

        Returns:
            Stdin content as string.
        """
        ...


class FileDiscoveryPort(ABC):
    """Driven port for discovering files to lint."""

    @abstractmethod
    def discover(self, paths: list[Path], patterns: list[str]) -> list[Path]:
        """Discover files matching patterns.

        Args:
            paths: Root paths to search.
            patterns: Glob patterns to match.

        Returns:
            List of discovered file paths.
        """
        ...


class SkillPackPort(ABC):
    """Driven port for emitting skill packs."""

    @abstractmethod
    def emit(self, rules: list[dict[str, Any]], out_dir: Path) -> None:
        """Emit skill pack files.

        Args:
            rules: List of rule definitions.
            out_dir: Output directory.
        """
        ...


class LintUseCase(ABC):
    """Driver port for linting use case."""

    @abstractmethod
    def execute(
        self,
        paths: list[Path],
        patterns: list[str],
        fail_on_warn: bool,
        format_json: bool,
    ) -> int:
        """Execute linting.

        Args:
            paths: Paths to lint.
            patterns: Glob patterns.
            fail_on_warn: Exit with error code on warnings.
            format_json: Output as JSON.

        Returns:
            Exit code (0 = success, 1 = violations found).
        """
        ...


class SkillPackUseCase(ABC):
    """Driver port for skill pack generation use case."""

    @abstractmethod
    def execute(self, out_dir: Path) -> int:
        """Execute skill pack generation.

        Args:
            out_dir: Output directory.

        Returns:
            Exit code (0 = success).
        """
        ...
