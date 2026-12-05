import os
import re
import subprocess
import sys
from pathlib import Path
from typing import Any

_MUTATION_RULES: list[tuple[str, re.Pattern[str], str]] = [
    ("Flip equality operator == to !=", re.compile(r"=="), "!="),
    ("Flip inequality operator != to ==", re.compile(r"!="), "=="),
    ("Flip Python True to False", re.compile(r"\bTrue\b"), "False"),
    ("Flip Python False to True", re.compile(r"\bFalse\b"), "True"),
    ("Flip JS/TS true to false", re.compile(r"\btrue\b"), "false"),
    ("Flip JS/TS false to true", re.compile(r"\bfalse\b"), "true"),
    (
        "Nullify Python return value",
        re.compile(r"^([ \t]+return\s+)(?!None\b).+$", re.MULTILINE),
        r"\1None",
    ),
    (
        "Nullify JS/TS return value",
        re.compile(r"^([ \t]+return\s+)(?!null\b).+?;$", re.MULTILINE),
        r"\1null;",
    ),
]


def run_single_test_file(
    worktree_path: Path,
    framework: str,
    test_file: str,
    timeout: int = 90,
) -> tuple[bool, str]:
    """Execute a specific test file inside an isolated worktree without shell expansion."""
    root = worktree_path.resolve()
    target = (root / test_file).resolve()
    if not target.is_relative_to(root) or not target.is_file():
        return False, f"Test file not found in worktree: {test_file}"

    fw = framework.lower().strip()
    npx_cmd = "npx.cmd" if os.name == "nt" else "npx"

    if "pytest" in fw or test_file.endswith(".py"):
        argv = [sys.executable, "-m", "pytest", "-v", test_file]
    elif "vitest" in fw:
        argv = [npx_cmd, "vitest", "run", test_file]
    elif "jest" in fw:
        argv = [npx_cmd, "jest", test_file]
    else:
        return False, f"Unsupported test framework: {framework}"

    try:
        env = os.environ.copy()
        existing_pp = env.get("PYTHONPATH", "")
        env["PYTHONPATH"] = f"{root}{os.pathsep}{existing_pp}" if existing_pp else str(root)
        res = subprocess.run(
            argv,
            cwd=str(root),
            shell=False,
            capture_output=True,
            text=True,
            timeout=timeout,
            env=env,
        )
        output = f"$ {' '.join(argv)} (exit={res.returncode})\n{res.stdout}\n{res.stderr}".strip()
        return res.returncode == 0, output
    except (subprocess.TimeoutExpired, OSError) as exc:
        return False, f"Test execution failed: {exc}"


def generate_controlled_mutants(
    worktree_path: Path,
    target_files: list[str],
    max_mutants: int = 5,
) -> list[dict[str, str]]:
    """Generate controlled single-point source mutations on non-test changed files."""
    root = worktree_path.resolve()
    mutants: list[dict[str, str]] = []

    for rel_path in target_files:
        lower = rel_path.lower()
        if "test" in lower or lower.endswith((".md", ".json", ".txt", ".yml", ".yaml")):
            continue

        file_path = (root / rel_path).resolve()
        if not file_path.is_relative_to(root) or not file_path.is_file():
            continue

        try:
            original = file_path.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            continue

        for desc, pattern, replacement in _MUTATION_RULES:
            mutated, count = pattern.subn(replacement, original, count=1)
            if count > 0 and mutated != original:
                mutants.append(
                    {
                        "file": rel_path,
                        "description": desc,
                        "original_content": original,
                        "mutated_content": mutated,
                    }
                )
                if len(mutants) >= max_mutants:
                    return mutants

    return mutants


def run_mutation_testing(
    worktree_path: Path,
    framework: str,
    functional_test_file: str,
    target_files: list[str],
    max_mutants: int = 5,
) -> tuple[int, int, float, list[dict[str, Any]]]:
    """Run functional tests against controlled mutants and compute the mutation score."""
    mutants = generate_controlled_mutants(
        worktree_path=worktree_path,
        target_files=target_files,
        max_mutants=max_mutants,
    )
    if not mutants:
        return 0, 0, 0.0, []

    root = worktree_path.resolve()
    results: list[dict[str, Any]] = []
    killed = 0

    for mutant in mutants:
        target = (root / mutant["file"]).resolve()
        try:
            target.write_text(mutant["mutated_content"], encoding="utf-8")
            passed, _ = run_single_test_file(
                worktree_path=root,
                framework=framework,
                test_file=functional_test_file,
                timeout=60,
            )
            is_killed = not passed
            if is_killed:
                killed += 1
            results.append(
                {
                    "file": mutant["file"],
                    "description": mutant["description"],
                    "killed": is_killed,
                }
            )
        finally:
            target.write_text(mutant["original_content"], encoding="utf-8")

    total = len(mutants)
    score = round(killed / total, 4) if total > 0 else 0.0
    return total, killed, score, results
