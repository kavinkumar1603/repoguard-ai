import json
import re
import tomllib
from pathlib import Path
from typing import Any

from app.services.intelligence.discovery import DiscoveredFile

FRAMEWORK_SIGNATURES: dict[str, tuple[str, str]] = {
    # Frontend
    "react": ("React", "frontend"),
    "react-dom": ("React", "frontend"),
    "next": ("Next.js", "frontend"),
    "vue": ("Vue", "frontend"),
    "nuxt": ("Nuxt", "frontend"),
    "@angular/core": ("Angular", "frontend"),
    "svelte": ("Svelte", "frontend"),
    "vite": ("Vite", "build"),
    "tailwindcss": ("Tailwind CSS", "frontend"),
    "@tailwindcss/vite": ("Tailwind CSS", "frontend"),
    "react-router-dom": ("React Router", "frontend"),
    "@reduxjs/toolkit": ("Redux Toolkit", "frontend"),
    # Node.js Backend
    "express": ("Express", "backend"),
    "fastify": ("Fastify", "backend"),
    "@nestjs/core": ("NestJS", "backend"),
    "koa": ("Koa", "backend"),
    "hono": ("Hono", "backend"),
    "mongoose": ("Mongoose", "database"),
    "prisma": ("Prisma", "database"),
    "@prisma/client": ("Prisma", "database"),
    "sequelize": ("Sequelize", "database"),
    "typeorm": ("TypeORM", "database"),
    # Python Backend
    "fastapi": ("FastAPI", "backend"),
    "django": ("Django", "backend"),
    "flask": ("Flask", "backend"),
    "starlette": ("Starlette", "backend"),
    "sqlalchemy": ("SQLAlchemy", "database"),
    "pydantic": ("Pydantic", "backend"),
    # Testing
    "jest": ("Jest", "testing"),
    "vitest": ("Vitest", "testing"),
    "mocha": ("Mocha", "testing"),
    "@testing-library/react": ("React Testing Library", "testing"),
    "playwright": ("Playwright", "testing"),
    "@playwright/test": ("Playwright", "testing"),
    "cypress": ("Cypress", "testing"),
    "pytest": ("Pytest", "testing"),
}

_REQ_LINE_RE = re.compile(r"^\s*([A-Za-z0-9_.-]+)")


def _parse_package_json(path: Path, rel_path: str) -> dict[str, Any] | None:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError):
        return None
    if not isinstance(data, dict):
        return None

    deps = data.get("dependencies") if isinstance(data.get("dependencies"), dict) else {}
    dev_deps = (
        data.get("devDependencies") if isinstance(data.get("devDependencies"), dict) else {}
    )
    scripts = data.get("scripts") if isinstance(data.get("scripts"), dict) else {}

    return {
        "file": rel_path,
        "ecosystem": "npm",
        "name": data.get("name"),
        "main": data.get("main"),
        "dependencies": deps,
        "dev_dependencies": dev_deps,
        "scripts": scripts,
    }


def _parse_requirements_txt(path: Path, rel_path: str) -> dict[str, Any] | None:
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except (OSError, UnicodeDecodeError):
        return None

    deps: dict[str, str] = {}
    for line in lines:
        stripped = line.strip()
        if not stripped or stripped.startswith(("#", "-", "git+")):
            continue
        match = _REQ_LINE_RE.match(stripped)
        if match:
            pkg = match.group(1)
            spec = stripped[len(pkg) :].strip() or "*"
            deps[pkg] = spec

    return {
        "file": rel_path,
        "ecosystem": "pip",
        "dependencies": deps,
        "dev_dependencies": {},
        "scripts": {},
    }


def _parse_pyproject_toml(path: Path, rel_path: str) -> dict[str, Any] | None:
    try:
        data = tomllib.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, tomllib.TOMLDecodeError):
        return None

    deps: dict[str, str] = {}
    project = data.get("project")
    if isinstance(project, dict):
        raw_deps = project.get("dependencies")
        if isinstance(raw_deps, list):
            for item in raw_deps:
                if isinstance(item, str):
                    match = _REQ_LINE_RE.match(item.strip())
                    if match:
                        pkg = match.group(1)
                        deps[pkg] = item[len(pkg) :].strip() or "*"

    poetry_deps = (
        data.get("tool", {}).get("poetry", {}).get("dependencies")
        if isinstance(data.get("tool"), dict)
        else None
    )
    if isinstance(poetry_deps, dict):
        for pkg, spec in poetry_deps.items():
            if pkg.lower() != "python":
                deps[pkg] = str(spec)

    has_pytest_config = isinstance(
        data.get("tool", {}).get("pytest") if isinstance(data.get("tool"), dict) else None,
        dict,
    )

    return {
        "file": rel_path,
        "ecosystem": "python",
        "dependencies": deps,
        "dev_dependencies": {},
        "scripts": {},
        "has_pytest_config": has_pytest_config,
    }


def analyze_manifests(
    files: list[DiscoveredFile], lockfiles: list[str]
) -> dict[str, Any]:
    """Parse dependency manifests and infer package managers, frameworks, and test commands."""
    manifests: list[dict[str, Any]] = []
    package_managers: set[str] = set()
    frameworks: set[str] = set()
    test_frameworks: set[str] = set()
    test_commands: list[str] = []

    for lock in lockfiles:
        name = Path(lock).name
        if name == "package-lock.json":
            package_managers.add("npm")
        elif name == "yarn.lock":
            package_managers.add("yarn")
        elif name == "pnpm-lock.yaml":
            package_managers.add("pnpm")
        elif name == "poetry.lock":
            package_managers.add("poetry")

    for item in files:
        filename = Path(item.relative_path).name.lower()
        parsed: dict[str, Any] | None = None

        if filename == "package.json":
            parsed = _parse_package_json(item.absolute_path, item.relative_path)
            if parsed:
                package_managers.add("npm")
                for script_name, script_cmd in parsed.get("scripts", {}).items():
                    if "test" in script_name.lower() and isinstance(script_cmd, str):
                        prefix = (
                            f"cd {Path(item.relative_path).parent.as_posix()} && "
                            if Path(item.relative_path).parent.as_posix() != "."
                            else ""
                        )
                        test_commands.append(f"{prefix}npm run {script_name}")
        elif filename.startswith("requirements") and filename.endswith(".txt"):
            parsed = _parse_requirements_txt(item.absolute_path, item.relative_path)
            if parsed:
                package_managers.add("pip")
        elif filename == "pyproject.toml":
            parsed = _parse_pyproject_toml(item.absolute_path, item.relative_path)
            if parsed:
                package_managers.add("pip")
                if parsed.get("has_pytest_config"):
                    test_frameworks.add("Pytest")
                    test_commands.append("pytest")

        if parsed:
            manifests.append(parsed)
            all_pkgs = {
                **parsed.get("dependencies", {}),
                **parsed.get("dev_dependencies", {}),
            }
            for pkg_name in all_pkgs:
                sig = FRAMEWORK_SIGNATURES.get(pkg_name.lower())
                if sig:
                    fw_name, category = sig
                    if category == "testing":
                        test_frameworks.add(fw_name)
                        if fw_name == "Pytest" and "pytest" not in test_commands:
                            test_commands.append("pytest")
                    else:
                        frameworks.add(fw_name)

    return {
        "package_managers": sorted(package_managers),
        "manifests": manifests,
        "frameworks": sorted(frameworks),
        "test_frameworks": sorted(test_frameworks),
        "test_commands": sorted(set(test_commands)),
    }
