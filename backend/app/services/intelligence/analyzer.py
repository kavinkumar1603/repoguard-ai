from collections import Counter
from pathlib import Path
from typing import Any

from app.services.intelligence.ast_parser import parse_source_files
from app.services.intelligence.discovery import DiscoveredFile, discover_repository_files
from app.services.intelligence.manifests import analyze_manifests

_ENTRY_POINT_FILENAMES = {
    "main.py": "Python entry point",
    "app.py": "Python application entry point",
    "manage.py": "Django management entry point",
    "server.js": "Node.js server entry point",
    "server.ts": "Node.js TypeScript server entry point",
    "index.js": "JavaScript module/server entry point",
    "index.ts": "TypeScript module/server entry point",
    "main.tsx": "React TypeScript entry point",
    "main.jsx": "React JavaScript entry point",
    "index.tsx": "React TypeScript entry point",
    "index.jsx": "React JavaScript entry point",
}


def _is_test_file(rel_path: str) -> bool:
    p = Path(rel_path)
    name = p.name.lower()
    parts = {part.lower() for part in p.parts}
    if "tests" in parts or "__tests__" in parts or "test" in parts:
        return True
    if name.startswith("test_") or name.endswith("_test.py"):
        return True
    if any(
        name.endswith(suffix)
        for suffix in (".test.js", ".test.jsx", ".test.ts", ".test.tsx", ".spec.js", ".spec.jsx", ".spec.ts", ".spec.tsx")
    ):
        return True
    return False


def _detect_entry_points(
    files: list[DiscoveredFile], manifests: list[dict[str, Any]]
) -> list[dict[str, str]]:
    entry_points: list[dict[str, str]] = []
    seen: set[str] = set()

    for manifest in manifests:
        main_field = manifest.get("main")
        if isinstance(main_field, str) and main_field.strip():
            manifest_dir = Path(manifest["file"]).parent
            resolved = (
                (manifest_dir / main_field).as_posix()
                if manifest_dir.as_posix() != "."
                else main_field.lstrip("./")
            )
            if resolved not in seen:
                seen.add(resolved)
                entry_points.append(
                    {
                        "path": resolved,
                        "reason": f"Declared in {manifest['file']} (main)",
                    }
                )

    for item in files:
        if _is_test_file(item.relative_path):
            continue
        p = Path(item.relative_path)
        filename = p.name.lower()
        if filename in _ENTRY_POINT_FILENAMES and len(p.parts) <= 3:
            if item.relative_path not in seen:
                seen.add(item.relative_path)
                entry_points.append(
                    {
                        "path": item.relative_path,
                        "reason": _ENTRY_POINT_FILENAMES[filename],
                    }
                )

    return entry_points


def analyze_repository(repo_path: Path) -> dict[str, Any]:
    """Run the Repository Intelligence Engine on a cloned repository directory."""
    if not repo_path.exists() or not repo_path.is_dir():
        raise FileNotFoundError(f"Repository path does not exist: {repo_path}")

    discovery = discover_repository_files(repo_path)
    manifest_info = analyze_manifests(discovery.files, discovery.lockfiles)
    ast_info = parse_source_files(discovery.files)

    language_counts: Counter[str] = Counter()
    unsupported_files: list[dict[str, str]] = []
    file_entries: list[dict[str, Any]] = []
    test_files: list[str] = []

    for item in discovery.files:
        if item.language:
            language_counts[item.language] += 1
        elif item.extension:
            unsupported_files.append(
                {"path": item.relative_path, "extension": item.extension}
            )

        if _is_test_file(item.relative_path):
            test_files.append(item.relative_path)

        file_entries.append(
            {
                "path": item.relative_path,
                "language": item.language or "Unsupported",
                "size_bytes": item.size_bytes,
            }
        )

    primary_language = (
        language_counts.most_common(1)[0][0] if language_counts else None
    )

    entry_points = _detect_entry_points(
        discovery.files, manifest_info["manifests"]
    )

    return {
        "summary": {
            "total_files": len(discovery.files),
            "total_directories": len(discovery.directories),
            "primary_language": primary_language,
            "languages": dict(language_counts.most_common()),
            "frameworks": manifest_info["frameworks"],
            "unsupported_files_count": len(unsupported_files),
        },
        "structure": {
            "directories": discovery.directories,
            "files": file_entries,
            "unsupported_files": unsupported_files,
        },
        "dependencies": {
            "package_managers": manifest_info["package_managers"],
            "manifests": manifest_info["manifests"],
        },
        "entry_points": entry_points,
        "api_endpoints": ast_info["api_endpoints"],
        "database_models": ast_info["database_models"],
        "symbols": {
            "classes": ast_info["classes"],
            "functions": ast_info["functions"],
        },
        "imports": ast_info["imports"],
        "tests": {
            "test_files": sorted(test_files),
            "test_frameworks": manifest_info["test_frameworks"],
            "test_commands": manifest_info["test_commands"],
        },
    }
