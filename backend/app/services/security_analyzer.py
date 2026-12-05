import json
import re
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any

from app.services.intelligence.discovery import discover_repository_files
from app.services.intelligence.manifests import analyze_manifests

SECURITY_DISCLAIMER = (
    "Static analysis identifies known patterns and potential risks; "
    "it does not prove that an application is secure."
)

_AUTH_DIFF_RE = re.compile(
    r"\b(auth|jwt|bearer|token|session|login|logout|permission|role|rbac|isAuthenticated|login_required|get_current_user|allow_origins)\b",
    re.IGNORECASE,
)

_PATTERN_RULES: list[tuple[str, str, str, str, re.Pattern[str]]] = [
    (
        "RG-SEC-001",
        "high",
        "command_injection",
        "Potential command injection via shell execution or dynamic eval.",
        re.compile(r"\b(os\.system|eval|exec|child_process\.exec)\s*\(|shell\s*=\s*True"),
    ),
    (
        "RG-SEC-002",
        "high",
        "sql_injection",
        "Potential SQL injection via formatted or concatenated SQL query string.",
        re.compile(
            r"(?:f[\"']|[\"'`]\s*\+).*?\b(SELECT|INSERT|UPDATE|DELETE)\b.*?\b(FROM|INTO|SET|WHERE)\b",
            re.IGNORECASE,
        ),
    ),
    (
        "RG-SEC-003",
        "high",
        "hardcoded_secret",
        "Potential hardcoded credential, API key, or secret literal.",
        re.compile(
            r"\b(api_key|secret_key|password|passwd|private_key|access_token)\b\s*[:=]\s*[\"'][A-Za-z0-9_\-]{8,}[\"']",
            re.IGNORECASE,
        ),
    ),
    (
        "RG-SEC-004",
        "medium",
        "unsafe_input_handling",
        "Potential XSS / unsafe DOM injection.",
        re.compile(r"(dangerouslySetInnerHTML|\.innerHTML\s*=|document\.write\s*\()"),
    ),
    (
        "RG-SEC-005",
        "medium",
        "insecure_api_handling",
        "TLS verification disabled (verify=False or rejectUnauthorized: false).",
        re.compile(r"(verify\s*=\s*False|rejectUnauthorized\s*:\s*false)"),
    ),
]


def _extract_dependencies_map(worktree_path: Path) -> dict[tuple[str, str], str]:
    discovery = discover_repository_files(worktree_path)
    manifest_info = analyze_manifests(discovery.files, discovery.lockfiles)
    deps: dict[tuple[str, str], str] = {}
    for manifest in manifest_info.get("manifests", []):
        eco = str(manifest.get("ecosystem", "unknown"))
        for section in ("dependencies", "dev_dependencies"):
            for pkg, ver in manifest.get(section, {}).items():
                deps[(eco, str(pkg))] = str(ver)
    return deps


def diff_dependencies(
    orig_wt: Path, agent_wt: Path
) -> tuple[list[dict[str, str]], list[dict[str, str]]]:
    """Compare dependency manifests between original and agent worktrees."""
    orig_deps = _extract_dependencies_map(orig_wt)
    agent_deps = _extract_dependencies_map(agent_wt)

    added = [
        {"ecosystem": eco, "package": pkg, "version": ver}
        for (eco, pkg), ver in sorted(agent_deps.items())
        if (eco, pkg) not in orig_deps
    ]
    removed = [
        {"ecosystem": eco, "package": pkg, "version": ver}
        for (eco, pkg), ver in sorted(orig_deps.items())
        if (eco, pkg) not in agent_deps
    ]
    return added, removed


def detect_auth_changes(patch_text: str | None) -> list[dict[str, Any]]:
    """Inspect unified diff lines for authentication or authorization changes."""
    if not patch_text:
        return []

    changes: list[dict[str, Any]] = []
    current_file = "unknown"
    for line in patch_text.splitlines():
        if line.startswith("+++ b/"):
            current_file = line[6:].strip()
            continue
        if (line.startswith("+") or line.startswith("-")) and not line.startswith(
            ("+++", "---")
        ):
            match = _AUTH_DIFF_RE.search(line)
            if match:
                changes.append(
                    {
                        "file": current_file,
                        "change_type": "added" if line.startswith("+") else "removed",
                        "keyword": match.group(1),
                        "line_preview": line[:160],
                    }
                )
    return changes[:30]


def _run_semgrep(target_dir: Path) -> tuple[bool, list[dict[str, Any]]]:
    semgrep_bin = shutil.which("semgrep")
    if not semgrep_bin:
        return False, []

    try:
        res = subprocess.run(
            [semgrep_bin, "--json", "--config", "auto", "--quiet", str(target_dir)],
            shell=False,
            capture_output=True,
            text=True,
            timeout=90,
        )
        data = json.loads(res.stdout or "{}")
        findings: list[dict[str, Any]] = []
        for item in data.get("results", []):
            abs_path = Path(item.get("path", ""))
            try:
                rel = abs_path.resolve().relative_to(target_dir.resolve()).as_posix()
            except ValueError:
                rel = str(abs_path)
            findings.append(
                {
                    "tool": "semgrep",
                    "rule_id": item.get("check_id", "semgrep-rule"),
                    "severity": str(
                        item.get("extra", {}).get("severity", "medium")
                    ).lower(),
                    "category": "security",
                    "file": rel,
                    "line": item.get("start", {}).get("line", 0),
                    "message": item.get("extra", {}).get("message", "Semgrep finding"),
                }
            )
        return True, findings
    except (OSError, subprocess.TimeoutExpired, json.JSONDecodeError):
        return False, []


def _run_bandit(target_dir: Path) -> tuple[bool, list[dict[str, Any]]]:
    try:
        res = subprocess.run(
            [
                sys.executable,
                "-m",
                "bandit",
                "-f",
                "json",
                "-q",
                "-r",
                str(target_dir),
            ],
            shell=False,
            capture_output=True,
            text=True,
            timeout=60,
        )
        data = json.loads(res.stdout or "{}")
        findings: list[dict[str, Any]] = []
        for item in data.get("results", []):
            abs_path = Path(item.get("filename", ""))
            try:
                rel = abs_path.resolve().relative_to(target_dir.resolve()).as_posix()
            except ValueError:
                rel = str(abs_path)
            findings.append(
                {
                    "tool": "bandit",
                    "rule_id": item.get("test_id", "B000"),
                    "severity": str(item.get("issue_severity", "medium")).lower(),
                    "category": "security",
                    "file": rel,
                    "line": item.get("line_number", 0),
                    "message": item.get("issue_text", "Bandit security issue"),
                }
            )
        return True, findings
    except (OSError, subprocess.TimeoutExpired, json.JSONDecodeError):
        return False, []


def _run_ruff(target_dir: Path) -> tuple[bool, list[dict[str, Any]]]:
    try:
        res = subprocess.run(
            [
                sys.executable,
                "-m",
                "ruff",
                "check",
                "--output-format",
                "json",
                str(target_dir),
            ],
            shell=False,
            capture_output=True,
            text=True,
            timeout=60,
        )
        items = json.loads(res.stdout or "[]")
        if not isinstance(items, list):
            return False, []
        findings: list[dict[str, Any]] = []
        for item in items:
            abs_path = Path(item.get("filename", ""))
            try:
                rel = abs_path.resolve().relative_to(target_dir.resolve()).as_posix()
            except ValueError:
                rel = str(abs_path)
            findings.append(
                {
                    "tool": "ruff",
                    "rule_id": item.get("code", "RUFF"),
                    "severity": "low",
                    "category": "code_quality",
                    "file": rel,
                    "line": item.get("location", {}).get("row", 0),
                    "message": item.get("message", "Code quality issue"),
                }
            )
        return True, findings
    except (OSError, subprocess.TimeoutExpired, json.JSONDecodeError):
        return False, []


def _run_pattern_scanner(target_dir: Path) -> list[dict[str, Any]]:
    discovery = discover_repository_files(target_dir)
    findings: list[dict[str, Any]] = []
    for item in discovery.files:
        if item.size_bytes > 500_000:
            continue
        if item.extension not in {".py", ".js", ".mjs", ".cjs", ".jsx", ".ts", ".tsx"}:
            continue
        try:
            lines = item.absolute_path.read_text(
                encoding="utf-8", errors="replace"
            ).splitlines()
        except OSError:
            continue

        for line_no, line in enumerate(lines, start=1):
            for rule_id, severity, category, message, pattern in _PATTERN_RULES:
                if pattern.search(line):
                    findings.append(
                        {
                            "tool": "repoguard-static",
                            "rule_id": rule_id,
                            "severity": severity,
                            "category": category,
                            "file": item.relative_path,
                            "line": line_no,
                            "message": message,
                        }
                    )
    return findings


def _scan_worktree(target_dir: Path) -> tuple[list[str], list[dict[str, Any]]]:
    tools_used: list[str] = ["repoguard-static"]
    findings: list[dict[str, Any]] = _run_pattern_scanner(target_dir)

    semgrep_ok, semgrep_findings = _run_semgrep(target_dir)
    if semgrep_ok:
        tools_used.append("semgrep")
        findings.extend(semgrep_findings)

    bandit_ok, bandit_findings = _run_bandit(target_dir)
    if bandit_ok:
        tools_used.append("bandit")
        findings.extend(bandit_findings)

    ruff_ok, ruff_findings = _run_ruff(target_dir)
    if ruff_ok:
        tools_used.append("ruff")
        findings.extend(ruff_findings)

    return tools_used, findings


def _finding_fingerprint(finding: dict[str, Any]) -> tuple[str, str, str, str]:
    return (
        str(finding.get("tool", "")),
        str(finding.get("rule_id", "")),
        str(finding.get("file", "")),
        str(finding.get("message", "")),
    )


def compare_security_and_quality(
    orig_wt: Path,
    agent_wt: Path,
    modified_files: list[str],
    patch_text: str | None,
) -> dict[str, Any]:
    """Run static security & quality scans on original and agent worktrees and attribute findings."""
    tools_orig, orig_findings = _scan_worktree(orig_wt)
    tools_agent, agent_findings = _scan_worktree(agent_wt)
    tools_used = sorted(set([*tools_orig, *tools_agent]))

    orig_fingerprints = {_finding_fingerprint(f) for f in orig_findings}
    modified_set = {m.strip().lstrip("./") for m in modified_files}

    attributed_findings: list[dict[str, Any]] = []
    newly_introduced_count = 0
    pre_existing_count = 0
    inconclusive_count = 0

    for finding in agent_findings:
        fp = _finding_fingerprint(finding)
        rel_file = str(finding.get("file", "")).lstrip("./")
        if fp in orig_fingerprints:
            attribution = "pre_existing"
            pre_existing_count += 1
        elif rel_file in modified_set or not modified_set:
            attribution = "newly_introduced"
            newly_introduced_count += 1
        else:
            attribution = "inconclusive"
            inconclusive_count += 1

        attributed_findings.append({**finding, "attribution": attribution})

    added_deps, removed_deps = diff_dependencies(orig_wt, agent_wt)
    auth_changes = detect_auth_changes(patch_text)

    return {
        "tools_used": tools_used,
        "added_dependencies": added_deps,
        "removed_dependencies": removed_deps,
        "auth_changes": auth_changes,
        "findings": attributed_findings,
        "newly_introduced_count": newly_introduced_count,
        "pre_existing_count": pre_existing_count,
        "inconclusive_count": inconclusive_count,
        "disclaimer": SECURITY_DISCLAIMER,
    }
