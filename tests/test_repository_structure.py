"""Smoke tests for the Week 1 repository skeleton."""

from importlib import import_module
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
PYTHON_PACKAGES = (
    "agent",
    "attacks",
    "baselines",
    "benchmark",
    "eval",
    "provenance",
    "recovery",
)
REQUIRED_DIRECTORIES = (
    *PYTHON_PACKAGES,
    "configs",
    "dashboard",
    "docs",
    "paper",
    "reports",
    "research",
    "runs",
    "tests",
)


def test_required_directories_exist() -> None:
    assert all((ROOT / directory).is_dir() for directory in REQUIRED_DIRECTORIES)


def test_python_packages_are_importable() -> None:
    for package in PYTHON_PACKAGES:
        assert import_module(package)


def test_research_contract_is_present() -> None:
    assert (ROOT / "research_contract.md").is_file()
