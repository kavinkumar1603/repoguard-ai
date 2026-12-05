from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any


class UnsupportedAgentProviderError(ValueError):
    """Raised when an unknown coding agent provider is requested."""


class AgentTimeoutError(TimeoutError):
    """Raised when a coding agent exceeds its configured execution timeout."""


class AgentExecutionError(RuntimeError):
    """Raised when a coding agent fails to produce a valid patch response."""


@dataclass(frozen=True)
class CodingAgentContext:
    """Sanitized benchmark context passed to every coding agent.

    Security invariant: never includes reference implementations, reference patches,
    or hidden/generated evaluation test suites.
    """

    task_id: str
    title: str
    description: str
    starting_commit_hash: str
    functional_requirements: list[str]
    acceptance_criteria: list[str]
    edge_cases: list[str]
    technical_constraints: list[str]
    unchanged_functionality: list[str]
    expected_behavior: str
    relevant_files: list[str]
    allowed_file_contents: dict[str, str]
    repository_summary: dict[str, Any] = field(default_factory=dict)
    temperature: float = 0.2
    timeout_seconds: int = 120


@dataclass(frozen=True)
class AgentPatchResult:
    """Normalized patch output returned by any coding agent provider adapter."""

    summary: str
    patch: str
    expected_changed_files: list[str]
    model_name: str
    prompt_tokens: int | None = None
    completion_tokens: int | None = None
    total_tokens: int | None = None


class BaseCodingAgentAdapter(ABC):
    """Provider-independent interface for API-based coding agents."""

    provider_name: str
    display_name: str
    default_model: str

    def __init__(self, model_name: str | None = None) -> None:
        self.model_name = (model_name or self.default_model).strip()

    @abstractmethod
    def generate_patch(self, context: CodingAgentContext) -> AgentPatchResult:
        """Generate a unified Git patch for the given sanitized task context."""
