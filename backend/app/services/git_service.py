import os
import re
import shutil
import stat
import subprocess
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urlparse

_OWNER_PATTERN = re.compile(r"^[A-Za-z0-9](?:[A-Za-z0-9-]{0,38})$")
_REPO_PATTERN = re.compile(r"^[A-Za-z0-9_.-]{1,100}$")
_SAFE_COMMIT_PATTERN = re.compile(r"^[0-9a-f]{40}$")


class InvalidRepositoryURLError(ValueError):
    """Raised when a repository URL is invalid or unsafe."""


class RepositoryUnavailableError(RuntimeError):
    """Raised when a remote repository is unreachable, private, or does not exist."""


class RepositoryCloneError(RuntimeError):
    """Raised when cloning or inspecting a repository fails."""


@dataclass(frozen=True)
class ParsedGitHubRepo:
    """Validated and normalized GitHub repository coordinates."""

    owner: str
    name: str
    canonical_url: str


def parse_and_validate_github_url(raw_url: str) -> ParsedGitHubRepo:
    """Validate that a URL points to a public GitHub repository via HTTPS."""
    if not isinstance(raw_url, str):
        raise InvalidRepositoryURLError("Repository URL must be a string.")

    cleaned = raw_url.strip()
    if not cleaned:
        raise InvalidRepositoryURLError("Repository URL is required.")

    if any(ch.isspace() for ch in cleaned):
        raise InvalidRepositoryURLError("Repository URL must not contain whitespace.")

    parsed = urlparse(cleaned)

    if parsed.scheme.lower() != "https":
        raise InvalidRepositoryURLError("Only HTTPS GitHub repository URLs are supported.")

    if parsed.username or parsed.password:
        raise InvalidRepositoryURLError("Repository URL must not include credentials.")

    if parsed.port is not None:
        raise InvalidRepositoryURLError("Repository URL must not specify a custom port.")

    if (parsed.hostname or "").lower() != "github.com":
        raise InvalidRepositoryURLError("Only github.com repository URLs are supported.")

    if parsed.query or parsed.fragment or parsed.params:
        raise InvalidRepositoryURLError("Repository URL must not include query parameters or fragments.")

    path = parsed.path.rstrip("/")
    if path.endswith(".git"):
        path = path[:-4]

    segments = [seg for seg in path.split("/") if seg]
    if len(segments) != 2:
        raise InvalidRepositoryURLError(
            "URL must match https://github.com/<owner>/<repository>."
        )

    owner, repo = segments
    if owner in {".", ".."} or repo in {".", ".."} or ".." in repo:
        raise InvalidRepositoryURLError("Repository URL contains unsafe path segments.")

    if not _OWNER_PATTERN.match(owner):
        raise InvalidRepositoryURLError("Invalid GitHub repository owner name.")

    if not _REPO_PATTERN.match(repo):
        raise InvalidRepositoryURLError("Invalid GitHub repository name.")

    canonical_url = f"https://github.com/{owner}/{repo}"
    return ParsedGitHubRepo(owner=owner, name=repo, canonical_url=canonical_url)


def _handle_remove_readonly(func, path, _exc_info) -> None:
    """Clear read-only bit on Windows .git pack files before unlinking."""
    os.chmod(path, stat.S_IWRITE)
    func(path)


def force_rmtree(path: Path) -> None:
    """Safely remove a directory tree on Windows, including read-only .git files."""
    if path.exists():
        shutil.rmtree(path, onexc=_handle_remove_readonly)


def get_controlled_workspace_root() -> Path:
    """Return the resolved root directory where cloned repositories are stored."""
    configured = os.getenv("REPOS_WORKSPACE_DIR", "../workspace/repos")
    root = Path(configured).expanduser()
    if not root.is_absolute():
        backend_dir = Path(__file__).resolve().parents[2]
        root = (backend_dir / root).resolve()
    else:
        root = root.resolve()
    root.mkdir(parents=True, exist_ok=True)
    return root


def build_repo_destination(
    owner: str, name: str, workspace_root: Path | None = None
) -> Path:
    """Construct a safe destination path inside the controlled workspace."""
    root = (workspace_root or get_controlled_workspace_root()).resolve()
    safe_dir_name = f"{owner}__{name}"
    destination = (root / safe_dir_name).resolve()
    if not destination.is_relative_to(root) or destination == root:
        raise InvalidRepositoryURLError("Resolved destination escapes controlled workspace.")
    return destination


def _git_env() -> dict[str, str]:
    """Build a non-interactive environment for Git subprocesses."""
    env = os.environ.copy()
    env["GIT_TERMINAL_PROMPT"] = "0"
    env["GIT_ASKPASS"] = ""
    env["GCM_INTERACTIVE"] = "never"
    return env


def _run_git(args: list[str], timeout: int) -> subprocess.CompletedProcess[str]:
    """Run a Git command safely without shell expansion or hooks execution."""
    cmd = [
        "git",
        "-c",
        f"core.hooksPath={os.devnull}",
        "-c",
        "core.fsmonitor=false",
        *args,
    ]
    return subprocess.run(
        cmd,
        shell=False,
        capture_output=True,
        text=True,
        timeout=timeout,
        env=_git_env(),
    )


def verify_public_github_repo(canonical_url: str, timeout: int = 15) -> None:
    """Check that the public GitHub repository exists and is reachable."""
    try:
        result = _run_git(
            ["ls-remote", "--exit-code", "--heads", "--", canonical_url],
            timeout=timeout,
        )
    except subprocess.TimeoutExpired as exc:
        raise RepositoryUnavailableError(
            "Timed out while verifying the remote GitHub repository."
        ) from exc
    except OSError as exc:
        raise RepositoryCloneError(f"Failed to invoke Git: {exc}") from exc

    if result.returncode != 0:
        raise RepositoryUnavailableError(
            "Repository is unavailable, private, or does not exist on GitHub."
        )


def clone_repository(
    canonical_url: str, destination: Path, timeout: int = 120
) -> tuple[str, str]:
    """Clone a repository into destination and return (branch, commit_hash)."""
    workspace_root = get_controlled_workspace_root()
    resolved_dest = destination.resolve()
    if not resolved_dest.is_relative_to(workspace_root) or resolved_dest == workspace_root:
        raise RepositoryCloneError("Refusing to clone outside the controlled workspace.")

    if resolved_dest.exists():
        force_rmtree(resolved_dest)

    try:
        clone_res = _run_git(
            ["clone", "--no-recurse-submodules", "--", canonical_url, str(resolved_dest)],
            timeout=timeout,
        )
    except subprocess.TimeoutExpired as exc:
        force_rmtree(resolved_dest)
        raise RepositoryCloneError("Timed out while cloning the repository.") from exc
    except OSError as exc:
        raise RepositoryCloneError(f"Failed to execute Git clone: {exc}") from exc

    if clone_res.returncode != 0:
        force_rmtree(resolved_dest)
        stderr = (clone_res.stderr or "").strip()
        raise RepositoryCloneError(
            f"Git clone failed: {stderr or 'unknown error'}"
        )

    try:
        branch_res = _run_git(
            ["-C", str(resolved_dest), "rev-parse", "--abbrev-ref", "HEAD"],
            timeout=15,
        )
        commit_res = _run_git(
            ["-C", str(resolved_dest), "rev-parse", "HEAD"],
            timeout=15,
        )
    except (subprocess.TimeoutExpired, OSError) as exc:
        raise RepositoryCloneError(
            f"Cloned repository but failed to read Git metadata: {exc}"
        ) from exc

    if branch_res.returncode != 0 or commit_res.returncode != 0:
        err_detail = (branch_res.stderr or commit_res.stderr or "").strip()
        raise RepositoryCloneError(
            f"Cloned repository has no valid HEAD commit or branch. {err_detail}".strip()
        )

    branch = branch_res.stdout.strip()
    commit_hash = commit_res.stdout.strip()

    if not _SAFE_COMMIT_PATTERN.match(commit_hash):
        raise RepositoryCloneError("Extracted commit hash is not a valid 40-character SHA.")

    return branch, commit_hash
