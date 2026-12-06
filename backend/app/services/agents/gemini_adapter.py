import concurrent.futures
import difflib
import json
import os

from app.schemas.reference_implementation import (
    GeneratedImplementationOutput,
    GeneratedPatchOutput,
)
from app.services.agents.base import (
    AgentExecutionError,
    AgentPatchResult,
    AgentTimeoutError,
    BaseCodingAgentAdapter,
    CodingAgentContext,
)
from app.services.ai.gemini_service import (
    GeminiConfigurationError,
    GeminiService,
    GeminiServiceError,
)

AGENT_SYSTEM_INSTRUCTION = """You are an AI software engineering agent participating in a benchmark evaluation.
You are given a repository at a specific starting commit, approved feature requirements,
and allowed source file contents.

Task Execution Instructions:
1. Implement all functional requirements and acceptance criteria cleanly.
2. Respect all technical constraints, edge cases, and unchanged functionality.
3. Output valid JSON matching the schema (`summary` and `file_changes`, where each entry has `path` and the complete updated `content`).
4. Do NOT modify `.env`, secrets, lockfiles, or `.git` files."""


def _build_agent_prompt(context: CodingAgentContext) -> str:
    payload = {
        "task_id": context.task_id,
        "title": context.title,
        "description": context.description,
        "starting_commit_hash": context.starting_commit_hash,
        "functional_requirements": context.functional_requirements,
        "acceptance_criteria": context.acceptance_criteria,
        "edge_cases": context.edge_cases,
        "technical_constraints": context.technical_constraints,
        "unchanged_functionality": context.unchanged_functionality,
        "expected_behavior": context.expected_behavior,
        "relevant_files": context.relevant_files,
        "repository_summary": context.repository_summary,
        "allowed_source_files": context.allowed_file_contents,
    }
    return (
        "Implement the feature task below and return a valid unified Git patch.\n\n"
        f"{json.dumps(payload, indent=2)}\n"
    )


class GeminiCodingAgentAdapter(BaseCodingAgentAdapter):
    """Coding agent adapter backed by the Google Gemini API."""

    provider_name = "gemini"
    display_name = "Google Gemini"
    default_model = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite")

    def generate_patch(self, context: CodingAgentContext) -> AgentPatchResult:
        prompt = _build_agent_prompt(context)

        try:
            service = GeminiService(model_name=self.model_name)
        except GeminiConfigurationError as exc:
            raise AgentExecutionError(str(exc)) from exc

        def _invoke():
            return service.generate_structured(
                prompt=prompt,
                system_instruction=AGENT_SYSTEM_INSTRUCTION,
                response_schema=GeneratedImplementationOutput,
                temperature=context.temperature,
            )

        executor = concurrent.futures.ThreadPoolExecutor(max_workers=1)
        future = executor.submit(_invoke)
        try:
            parsed, usage = future.result(timeout=context.timeout_seconds)
        except concurrent.futures.TimeoutError as exc:
            raise AgentTimeoutError(
                f"Gemini coding agent timed out after {context.timeout_seconds}s."
            ) from exc
        except GeminiServiceError as exc:
            raise AgentExecutionError(str(exc)) from exc
        finally:
            executor.shutdown(wait=False, cancel_futures=True)

        if isinstance(parsed, GeneratedPatchOutput):
            patch_text = parsed.patch
            changed_paths = parsed.expected_changed_files
        else:
            diff_chunks: list[str] = []
            changed_paths = []
            for change in parsed.file_changes:
                rel = change.path.strip().lstrip("./").replace("\\", "/")
                changed_paths.append(rel)
                orig_text = context.allowed_file_contents.get(rel)
                orig_lines = (
                    orig_text.splitlines(keepends=True) if orig_text is not None else []
                )
                from_file = f"a/{rel}" if orig_text is not None else "/dev/null"
                new_text = (
                    change.content
                    if change.content.endswith("\n")
                    else f"{change.content}\n"
                )
                diff_lines = list(
                    difflib.unified_diff(
                        orig_lines,
                        new_text.splitlines(keepends=True),
                        fromfile=from_file,
                        tofile=f"b/{rel}",
                    )
                )
                if diff_lines:
                    diff_chunks.append(
                        f"diff --git a/{rel} b/{rel}\n" + "".join(diff_lines)
                    )
            patch_text = "\n".join(diff_chunks)

        return AgentPatchResult(
            summary=parsed.summary,
            patch=patch_text,
            expected_changed_files=changed_paths,
            model_name=usage.model_name,
            prompt_tokens=usage.prompt_tokens,
            completion_tokens=usage.completion_tokens,
            total_tokens=usage.total_tokens,
        )
