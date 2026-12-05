import re
from pathlib import Path
from typing import Any

from app.schemas.task import GeneratedTaskCandidate

_ENDPOINT_CLAIM_RE = re.compile(
    r"\b(GET|POST|PUT|PATCH|DELETE)\s+(/[A-Za-z0-9_./{}-]*)",
    re.IGNORECASE,
)


def _normalize_title(title: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", title.lower()).strip()


def validate_generated_tasks(
    candidates: list[GeneratedTaskCandidate],
    analysis_report: dict[str, Any],
    repo_root: Path | None = None,
    existing_titles: list[str] | None = None,
) -> tuple[list[GeneratedTaskCandidate], list[str]]:
    """Validate AI-generated tasks against real repository files and existing features."""
    discovered_files = {
        f.get("path")
        for f in analysis_report.get("structure", {}).get("files", [])
        if isinstance(f, dict) and f.get("path")
    }
    existing_endpoints = {
        (str(ep.get("method", "")).upper(), str(ep.get("path", "")).rstrip("/") or "/")
        for ep in analysis_report.get("api_endpoints", [])
        if isinstance(ep, dict)
    }
    normalized_existing_titles = {
        _normalize_title(t) for t in (existing_titles or []) if t
    }

    accepted: list[GeneratedTaskCandidate] = []
    rejected_reasons: list[str] = []
    seen_batch_titles: set[str] = set()

    for candidate in candidates:
        norm_title = _normalize_title(candidate.title)
        if norm_title in normalized_existing_titles or norm_title in seen_batch_titles:
            rejected_reasons.append(
                f"Rejected '{candidate.title}': duplicate of an existing task."
            )
            continue

        # Verify relevant_files exist in the repository analysis or on disk
        valid_files: list[str] = []
        for rel_file in candidate.relevant_files:
            cleaned = rel_file.strip().lstrip("./")
            if cleaned in discovered_files:
                valid_files.append(cleaned)
            elif repo_root is not None:
                candidate_path = (repo_root / cleaned).resolve()
                if (
                    candidate_path.is_relative_to(repo_root.resolve())
                    and candidate_path.is_file()
                ):
                    valid_files.append(cleaned)

        if not valid_files:
            rejected_reasons.append(
                f"Rejected '{candidate.title}': none of the referenced relevant_files exist in the repository."
            )
            continue

        # Check if task claims to add an API endpoint that already exists
        combined_text = (
            f"{candidate.title}\n{candidate.description}\n"
            + "\n".join(candidate.functional_requirements)
        )
        duplicate_endpoint_found = False
        for method, path in _ENDPOINT_CLAIM_RE.findall(combined_text):
            norm_path = path.rstrip("/") or "/"
            if (method.upper(), norm_path) in existing_endpoints:
                # Inspect relevant files on disk if available to confirm
                rejected_reasons.append(
                    f"Rejected '{candidate.title}': endpoint {method.upper()} {norm_path} already exists in the repository."
                )
                duplicate_endpoint_found = True
                break

        if duplicate_endpoint_found:
            continue

        # Ensure acceptance criteria are concrete (not trivially short)
        if any(len(ac.strip()) < 10 for ac in candidate.acceptance_criteria):
            rejected_reasons.append(
                f"Rejected '{candidate.title}': acceptance criteria must be specific and testable."
            )
            continue

        # Update relevant_files to verified paths only
        verified_candidate = candidate.model_copy(update={"relevant_files": valid_files})
        seen_batch_titles.add(norm_title)
        accepted.append(verified_candidate)

    return accepted, rejected_reasons
