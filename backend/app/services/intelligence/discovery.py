from dataclasses import dataclass
from pathlib import Path

EXCLUDED_DIRS: frozenset[str] = frozenset(
    {
        "node_modules",
        ".git",
        ".venv",
        "venv",
        "env",
        "__pycache__",
        "dist",
        "build",
        ".next",
        ".nuxt",
        ".vite",
        ".turbo",
        "coverage",
        ".pytest_cache",
        ".mypy_cache",
        ".ruff_cache",
        "target",
        "out",
        "vendor",
        ".idea",
        ".vscode",
    }
)

EXCLUDED_FILES: frozenset[str] = frozenset(
    {
        "package-lock.json",
        "yarn.lock",
        "pnpm-lock.yaml",
        "poetry.lock",
        "Cargo.lock",
        "Thumbs.db",
        ".DS_Store",
    }
)

SECRET_EXTENSIONS: frozenset[str] = frozenset(
    {".pem", ".key", ".p12", ".pfx", ".crt", ".der"}
)

BINARY_AND_GENERATED_EXTENSIONS: frozenset[str] = frozenset(
    {
        ".pyc",
        ".pyo",
        ".pyd",
        ".exe",
        ".dll",
        ".so",
        ".dylib",
        ".db",
        ".sqlite",
        ".sqlite3",
        ".png",
        ".jpg",
        ".jpeg",
        ".gif",
        ".ico",
        ".svg",
        ".webp",
        ".woff",
        ".woff2",
        ".ttf",
        ".eot",
        ".mp3",
        ".mp4",
        ".zip",
        ".tar",
        ".gz",
        ".pdf",
        ".map",
    }
)

TREE_SITTER_LANGUAGES: dict[str, str] = {
    ".py": "Python",
    ".js": "JavaScript",
    ".mjs": "JavaScript",
    ".cjs": "JavaScript",
    ".jsx": "JavaScript (JSX)",
    ".ts": "TypeScript",
    ".tsx": "TypeScript (TSX)",
}

OTHER_KNOWN_LANGUAGES: dict[str, str] = {
    ".html": "HTML",
    ".htm": "HTML",
    ".css": "CSS",
    ".scss": "SCSS",
    ".sass": "Sass",
    ".json": "JSON",
    ".yaml": "YAML",
    ".yml": "YAML",
    ".toml": "TOML",
    ".md": "Markdown",
    ".sql": "SQL",
    ".prisma": "Prisma",
    ".sh": "Shell",
    ".ps1": "PowerShell",
    ".go": "Go",
    ".rs": "Rust",
    ".java": "Java",
    ".rb": "Ruby",
    ".php": "PHP",
    ".c": "C",
    ".cpp": "C++",
    ".h": "C/C++ Header",
    ".cs": "C#",
}


@dataclass(frozen=True)
class DiscoveredFile:
    """Metadata for a discovered repository file."""

    relative_path: str
    absolute_path: Path
    extension: str
    language: str | None
    is_tree_sitter_supported: bool
    size_bytes: int


@dataclass
class DiscoveryResult:
    """Result of scanning a repository directory."""

    directories: list[str]
    files: list[DiscoveredFile]
    lockfiles: list[str]


def _is_secret_or_generated(file_path: Path) -> bool:
    name = file_path.name
    lower = name.lower()
    if name in EXCLUDED_FILES:
        return True
    if lower.startswith(".env") and lower not in {".env.example", ".env.sample", ".env.template"}:
        return True
    if lower.endswith(".min.js") or lower.endswith(".min.css"):
        return True
    suffix = file_path.suffix.lower()
    if suffix in SECRET_EXTENSIONS or suffix in BINARY_AND_GENERATED_EXTENSIONS:
        return True
    return False


def discover_repository_files(repo_root: Path) -> DiscoveryResult:
    """Walk repo_root using pathlib while excluding build, secret, and vendor paths."""
    root = repo_root.resolve()
    directories: list[str] = []
    files: list[DiscoveredFile] = []
    lockfiles: list[str] = []

    def _walk(current: Path) -> None:
        try:
            entries = sorted(current.iterdir(), key=lambda p: (not p.is_dir(), p.name.lower()))
        except OSError:
            return

        for entry in entries:
            if entry.is_symlink():
                continue

            if entry.is_dir():
                if entry.name in EXCLUDED_DIRS:
                    continue
                rel_dir = entry.relative_to(root).as_posix()
                directories.append(rel_dir)
                _walk(entry)
                continue

            if entry.name in {"package-lock.json", "yarn.lock", "pnpm-lock.yaml", "poetry.lock"}:
                lockfiles.append(entry.relative_to(root).as_posix())
                continue

            if _is_secret_or_generated(entry):
                continue

            ext = entry.suffix.lower()
            ts_lang = TREE_SITTER_LANGUAGES.get(ext)
            known_lang = ts_lang or OTHER_KNOWN_LANGUAGES.get(ext)
            try:
                size_bytes = entry.stat().st_size
            except OSError:
                size_bytes = 0

            files.append(
                DiscoveredFile(
                    relative_path=entry.relative_to(root).as_posix(),
                    absolute_path=entry,
                    extension=ext,
                    language=known_lang,
                    is_tree_sitter_supported=ts_lang is not None,
                    size_bytes=size_bytes,
                )
            )

    _walk(root)
    return DiscoveryResult(directories=directories, files=files, lockfiles=lockfiles)
