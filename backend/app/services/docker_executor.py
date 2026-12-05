import os
import re
import subprocess
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any

EXECUTION_DIR = Path(__file__).resolve().parents[3] / "execution"

_PYTEST_PASSED_RE = re.compile(r"(\d+)\s+passed")
_PYTEST_FAILED_RE = re.compile(r"(\d+)\s+failed")
_PYTEST_ERROR_RE = re.compile(r"(\d+)\s+errors?")
_JS_PASSED_RE = re.compile(r"(\d+)\s+passed")
_JS_FAILED_RE = re.compile(r"(\d+)\s+failed")


class DockerUnavailableError(RuntimeError):
    """Raised when Docker CLI or daemon is unavailable."""


@dataclass(frozen=True)
class ContainerExecResult:
    """Result of running a single command inside an isolated Docker container."""

    exit_code: int
    passed: bool
    timed_out: bool
    duration_ms: int
    stdout: str
    stderr: str


def verify_docker_available(timeout: int = 10) -> None:
    """Ensure Docker CLI and daemon are reachable before running containers."""
    try:
        res = subprocess.run(
            ["docker", "info", "--format", "{{.ServerVersion}}"],
            shell=False,
            capture_output=True,
            text=True,
            timeout=timeout,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise DockerUnavailableError(f"Docker is unavailable: {exc}") from exc

    if res.returncode != 0:
        detail = (res.stderr or res.stdout or "").strip()
        raise DockerUnavailableError(
            f"Docker daemon is not running or unreachable: {detail}"
        )


def select_runtime_and_image(
    analysis_report: dict[str, Any] | None,
) -> tuple[str, str, Path]:
    """Select runtime ('python' or 'node'), Docker image tag, and Dockerfile path."""
    primary = str(
        (analysis_report or {}).get("summary", {}).get("primary_language", "")
    ).lower()
    if "javascript" in primary or "typescript" in primary:
        return "node", "repoguard-exec-node:latest", EXECUTION_DIR / "node.Dockerfile"
    return "python", "repoguard-exec-python:latest", EXECUTION_DIR / "python.Dockerfile"


def ensure_base_image(image_tag: str, dockerfile_path: Path) -> None:
    """Build the non-root execution base image if it does not already exist."""
    inspect_res = subprocess.run(
        ["docker", "image", "inspect", image_tag],
        shell=False,
        capture_output=True,
        text=True,
        timeout=15,
    )
    if inspect_res.returncode == 0:
        return

    if not dockerfile_path.is_file():
        raise DockerUnavailableError(f"Dockerfile not found: {dockerfile_path}")

    build_res = subprocess.run(
        [
            "docker",
            "build",
            "-t",
            image_tag,
            "-f",
            str(dockerfile_path),
            str(dockerfile_path.parent),
        ],
        shell=False,
        capture_output=True,
        text=True,
        timeout=300,
    )
    if build_res.returncode != 0:
        raise DockerUnavailableError(
            f"Failed to build execution image {image_tag}: {build_res.stderr.strip()}"
        )


def build_docker_run_args(
    container_name: str,
    image_tag: str,
    worktree_path: Path,
    command: list[str],
    cpu_limit: str = "1.0",
    memory_limit: str = "512m",
) -> list[str]:
    """Build a hardened `docker run` argument list with zero host-secret exposure."""
    resolved_wt = worktree_path.resolve()
    return [
        "docker",
        "run",
        "--rm",
        "--name",
        container_name,
        "--user",
        "10001:10001",
        "--network=none",
        "--cpus",
        cpu_limit,
        "--memory",
        memory_limit,
        "--pids-limit=128",
        "--cap-drop=ALL",
        "--security-opt=no-new-privileges:true",
        "--read-only",
        "--tmpfs",
        "/tmp:rw,noexec,nosuid,size=128m",
        "-e",
        "HOME=/tmp",
        "-e",
        "PYTHONDONTWRITEBYTECODE=1",
        "-e",
        "PYTHONPATH=/workspace",
        "-e",
        "CI=true",
        "-v",
        f"{resolved_wt}:/workspace:rw",
        "-w",
        "/workspace",
        image_tag,
        *command,
    ]


def execute_in_container(
    container_name: str,
    image_tag: str,
    worktree_path: Path,
    command: list[str],
    timeout_seconds: int = 120,
    cpu_limit: str = "1.0",
    memory_limit: str = "512m",
) -> ContainerExecResult:
    """Execute a command inside an isolated, network-disabled, non-root Docker container."""
    args = build_docker_run_args(
        container_name=container_name,
        image_tag=image_tag,
        worktree_path=worktree_path,
        command=command,
        cpu_limit=cpu_limit,
        memory_limit=memory_limit,
    )

    # Strip host environment secrets before invoking docker CLI
    clean_env = {
        k: v
        for k, v in os.environ.items()
        if k.upper() in {"PATH", "SYSTEMROOT", "COMSPEC", "TEMP", "TMP", "USERPROFILE"}
    }

    start = time.perf_counter()
    try:
        res = subprocess.run(
            args,
            shell=False,
            capture_output=True,
            text=True,
            timeout=timeout_seconds,
            env=clean_env,
        )
        duration_ms = int((time.perf_counter() - start) * 1000)
        return ContainerExecResult(
            exit_code=res.returncode,
            passed=(res.returncode == 0),
            timed_out=False,
            duration_ms=duration_ms,
            stdout=res.stdout or "",
            stderr=res.stderr or "",
        )
    except subprocess.TimeoutExpired as exc:
        duration_ms = int((time.perf_counter() - start) * 1000)
        force_remove_container(container_name)
        return ContainerExecResult(
            exit_code=124,
            passed=False,
            timed_out=True,
            duration_ms=duration_ms,
            stdout=(exc.stdout or "") if isinstance(exc.stdout, str) else "",
            stderr=f"Execution timed out after {timeout_seconds}s.",
        )


def force_remove_container(container_name: str) -> None:
    """Force-remove a container during timeout or cleanup."""
    subprocess.run(
        ["docker", "rm", "-f", container_name],
        shell=False,
        capture_output=True,
        text=True,
        timeout=15,
    )


def parse_test_counts(output: str) -> tuple[int, int, int]:
    """Extract (passed, failed, errors) counts from pytest/vitest/jest output."""
    passed = 0
    failed = 0
    errors = 0

    m_pass = _PYTEST_PASSED_RE.search(output) or _JS_PASSED_RE.search(output)
    if m_pass:
        passed = int(m_pass.group(1))

    m_fail = _PYTEST_FAILED_RE.search(output) or _JS_FAILED_RE.search(output)
    if m_fail:
        failed = int(m_fail.group(1))

    m_err = _PYTEST_ERROR_RE.search(output)
    if m_err:
        errors = int(m_err.group(1))

    return passed, failed, errors
