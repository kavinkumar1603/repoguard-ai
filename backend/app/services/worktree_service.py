import difflib
import os
import re
import shutil
import subprocess
import tempfile
from pathlib import Path

from app.schemas.reference_implementation import GeneratedFileChange

from app.services.git_service import force_rmtree

_COMMIT_SHA_RE = re.compile(r"^[0-9a-f]{40}$")
_DIFF_FILE_RE = re.compile(r"^(?:---|\+\+\+)\s+(?:a/|b/)?(.+?)(?:\t.*)?$", re.MULTILINE)


class WorktreeError(RuntimeError):
    """Raised when creating or cleaning up an isolated Git worktree fails."""


class InvalidPatchError(ValueError):
    """Raised when a generated Git patch is malformed, unsafe, or fails git apply --check."""


def get_worktree_root() -> Path:
    """Return the controlled root directory for isolated reference worktrees."""
    configured = os.getenv("REPOS_WORKTREE_DIR", "../workspace/worktrees")
    root = Path(configured).expanduser()
    if not root.is_absolute():
        backend_dir = Path(__file__).resolve().parents[2]
        root = (backend_dir / root).resolve()
    else:
        root = root.resolve()
    root.mkdir(parents=True, exist_ok=True)
    return root


def _git_env() -> dict[str, str]:
    env = os.environ.copy()
    env["GIT_TERMINAL_PROMPT"] = "0"
    env["GIT_ASKPASS"] = ""
    env["GCM_INTERACTIVE"] = "never"
    return env


def _run_git(args: list[str], timeout: int = 30) -> subprocess.CompletedProcess[str]:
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


def create_isolated_worktree(
    repo_path: Path, commit_hash: str, worktree_name: str
) -> Path:
    """Create a detached Git worktree at commit_hash without modifying the original repo."""
    if not _COMMIT_SHA_RE.match(commit_hash):
        raise WorktreeError(f"Invalid starting commit hash: {commit_hash}")

    resolved_repo = repo_path.resolve()
    if not resolved_repo.exists():
        raise WorktreeError(f"Original repository path does not exist: {resolved_repo}")

    safe_name = re.sub(r"[^A-Za-z0-9_.-]+", "_", worktree_name)
    root = get_worktree_root()
    worktree_path = (root / safe_name).resolve()
    if not worktree_path.is_relative_to(root) or worktree_path == root:
        raise WorktreeError("Worktree path escapes controlled worktree root.")

    if worktree_path.exists():
        _run_git(
            ["-C", str(resolved_repo), "worktree", "remove", "--force", str(worktree_path)]
        )
        force_rmtree(worktree_path)

    res = _run_git(
        [
            "-C",
            str(resolved_repo),
            "worktree",
            "add",
            "--detach",
            str(worktree_path),
            commit_hash,
        ],
        timeout=60,
    )
    if res.returncode != 0:
        raise WorktreeError(
            f"Failed to create Git worktree at {commit_hash}: {res.stderr.strip()}"
        )
    return worktree_path


def cleanup_worktree(repo_path: Path, worktree_path: Path) -> None:
    """Safely remove a temporary Git worktree."""
    root = get_worktree_root()
    resolved = worktree_path.resolve()
    if not resolved.is_relative_to(root) or resolved == root:
        return

    if repo_path.exists():
        _run_git(
            ["-C", str(repo_path.resolve()), "worktree", "remove", "--force", str(resolved)]
        )
    if resolved.exists():
        force_rmtree(resolved)


def build_unified_diff_from_file_changes(
    worktree_path: Path,
    file_changes: list[GeneratedFileChange],
) -> str:
    """Convert full-file changes into an exact unified Git diff against worktree_path."""
    root = worktree_path.resolve()
    diff_chunks: list[str] = []

    for change in file_changes:
        rel_path = change.path.strip().lstrip("./").replace("\\", "/")
        if not rel_path or rel_path.startswith("/") or (len(rel_path) >= 2 and rel_path[1] == ":"):
            raise InvalidPatchError(f"Unsafe file path in generated changes: {change.path}")
        parts = Path(rel_path).parts
        if ".." in parts or ".git" in parts:
            raise InvalidPatchError(f"Unsafe path traversal in generated changes: {change.path}")
        lower_name = Path(rel_path).name.lower()
        if (lower_name.startswith(".env") and lower_name != ".env.example") or lower_name.endswith(
            (".pem", ".key", ".p12", ".pfx")
        ):
            raise InvalidPatchError(f"Change targets restricted secret file: {rel_path}")

        target = (root / rel_path).resolve()
        if not target.is_relative_to(root):
            raise InvalidPatchError(f"Resolved path escapes worktree: {rel_path}")

        if target.is_file():
            orig_lines = target.read_text(encoding="utf-8", errors="replace").splitlines(keepends=True)
            from_file = f"a/{rel_path}"
        else:
            orig_lines = []
            from_file = "/dev/null"

        new_text = change.content if change.content.endswith("\n") else f"{change.content}\n"
        new_lines = new_text.splitlines(keepends=True)

        diff_lines = list(
            difflib.unified_diff(
                orig_lines,
                new_lines,
                fromfile=from_file,
                tofile=f"b/{rel_path}",
            )
        )
        if diff_lines:
            diff_chunks.append(f"diff --git a/{rel_path} b/{rel_path}\n" + "".join(diff_lines))

    if not diff_chunks:
        raise InvalidPatchError("Generated file changes produced no diff.")

    return "\n".join(diff_chunks)


def validate_patch_safety(patch_text: str) -> list[str]:
    """Verify unified diff structure and reject unsafe or secret file targets."""
    if not patch_text or not patch_text.strip():
        raise InvalidPatchError("Generated patch is empty.")

    if "@@" not in patch_text or ("--- " not in patch_text and "+++ " not in patch_text):
        raise InvalidPatchError("Generated output is not a valid unified Git diff.")

    target_files: list[str] = []
    for raw_path in _DIFF_FILE_RE.findall(patch_text):
        cleaned = raw_path.strip()
        if cleaned == "/dev/null":
            continue
        if cleaned.startswith(("/", "\\")) or (len(cleaned) >= 2 and cleaned[1] == ":"):
            raise InvalidPatchError(f"Patch contains absolute path: {cleaned}")
        parts = Path(cleaned).parts
        if ".." in parts or ".git" in parts:
            raise InvalidPatchError(f"Patch contains unsafe path: {cleaned}")
        lower_name = Path(cleaned).name.lower()
        if (lower_name.startswith(".env") and lower_name != ".env.example") or lower_name.endswith(
            (".pem", ".key", ".p12", ".pfx")
        ):
            raise InvalidPatchError(f"Patch targets restricted secret file: {cleaned}")
        if cleaned not in target_files:
            target_files.append(cleaned)

    if not target_files:
        raise InvalidPatchError("Patch does not target any valid repository files.")

    return target_files


def apply_and_commit_patch(
    worktree_path: Path, patch_text: str, commit_message: str
) -> tuple[str, list[str]]:
    """Validate with git apply --check, apply patch, and commit inside the isolated worktree."""
    validate_patch_safety(patch_text)

    normalized_patch = patch_text if patch_text.endswith("\n") else f"{patch_text}\n"
    tmp_path: Path | None = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w",
            suffix=".patch",
            encoding="utf-8",
            delete=False,
        ) as tmp:
            tmp.write(normalized_patch)
            tmp_path = Path(tmp.name)

        check_res = _run_git(
            ["-C", str(worktree_path), "apply", "--check", str(tmp_path)],
            timeout=30,
        )
        if check_res.returncode != 0:
            raise InvalidPatchError(
                f"Patch failed git apply --check: {check_res.stderr.strip() or 'invalid diff'}"
            )

        apply_res = _run_git(
            ["-C", str(worktree_path), "apply", "--whitespace=nowarn", str(tmp_path)],
            timeout=30,
        )
        if apply_res.returncode != 0:
            raise InvalidPatchError(
                f"Patch failed to apply: {apply_res.stderr.strip() or 'apply error'}"
            )
    finally:
        if tmp_path is not None and tmp_path.exists():
            tmp_path.unlink(missing_ok=True)

    status_res = _run_git(["-C", str(worktree_path), "status", "--porcelain"], timeout=15)
    changed_files: list[str] = []
    for line in status_res.stdout.splitlines():
        if len(line) >= 4:
            changed_files.append(line[3:].strip())

    if not changed_files:
        raise InvalidPatchError("Patch applied cleanly but produced no file changes.")

    add_res = _run_git(["-C", str(worktree_path), "add", "-A"], timeout=15)
    if add_res.returncode != 0:
        raise WorktreeError(f"Failed to stage reference changes: {add_res.stderr.strip()}")

    commit_res = _run_git(
        [
            "-C",
            str(worktree_path),
            "-c",
            "user.name=RepoGuard AI",
            "-c",
            "user.email=repoguard@local",
            "commit",
            "-m",
            commit_message,
        ],
        timeout=30,
    )
    if commit_res.returncode != 0:
        raise WorktreeError(f"Failed to commit reference changes: {commit_res.stderr.strip()}")

    rev_res = _run_git(["-C", str(worktree_path), "rev-parse", "HEAD"], timeout=15)
    if rev_res.returncode != 0:
        raise WorktreeError("Failed to read reference commit hash.")

    return rev_res.stdout.strip(), changed_files
