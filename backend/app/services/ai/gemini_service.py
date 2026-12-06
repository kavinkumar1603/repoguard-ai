import os
import time
from typing import TypeVar

from google import genai
from google.genai import errors as genai_errors
from google.genai import types
from pydantic import BaseModel, ValidationError

from app.schemas.task import AIUsageSummary

T = TypeVar("T", bound=BaseModel)


class GeminiConfigurationError(RuntimeError):
    """Raised when the Gemini API key or configuration is missing or invalid."""


class GeminiServiceError(RuntimeError):
    """Raised when a Gemini API request fails or returns invalid output."""


class GeminiService:
    """Reusable Google Gemini API client with structured JSON output and retries."""

    def __init__(
        self,
        api_key: str | None = None,
        model_name: str | None = None,
        max_retries: int = 3,
    ) -> None:
        resolved_key = (api_key or os.getenv("GEMINI_API_KEY", "")).strip()
        if not resolved_key or resolved_key == "your_gemini_api_key_here":
            raise GeminiConfigurationError(
                "GEMINI_API_KEY is not configured. Set a valid key in backend/.env."
            )

        self.model_name = (
            model_name or os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite")
        ).strip()
        self.max_retries = max_retries
        self._client = genai.Client(api_key=resolved_key)

    def generate_structured(
        self,
        prompt: str,
        system_instruction: str,
        response_schema: type[T],
        temperature: float = 0.2,
    ) -> tuple[T, AIUsageSummary]:
        """Call Gemini with a Pydantic response schema, retrying transient failures."""
        config = types.GenerateContentConfig(
            system_instruction=system_instruction,
            response_mime_type="application/json",
            response_schema=response_schema,
            temperature=temperature,
        )

        last_error: Exception | None = None
        for attempt in range(1, self.max_retries + 1):
            try:
                response = self._client.models.generate_content(
                    model=self.model_name,
                    contents=prompt,
                    config=config,
                )
                raw_text = (response.text or "").strip()
                if not raw_text:
                    raise GeminiServiceError("Gemini returned an empty response.")

                parsed = response_schema.model_validate_json(raw_text)
                usage_meta = getattr(response, "usage_metadata", None)
                usage = AIUsageSummary(
                    model_name=self.model_name,
                    prompt_tokens=getattr(usage_meta, "prompt_token_count", None),
                    completion_tokens=getattr(usage_meta, "candidates_token_count", None),
                    total_tokens=getattr(usage_meta, "total_token_count", None),
                )
                return parsed, usage
            except (ValidationError, GeminiServiceError) as exc:
                last_error = exc
                if attempt >= self.max_retries:
                    break
            except genai_errors.APIError as exc:
                last_error = exc
                # Retry rate limits (429) and transient server errors (5xx)
                status_code = getattr(exc, "code", None)
                if status_code not in {429, 500, 502, 503, 504} or attempt >= self.max_retries:
                    raise GeminiServiceError(f"Gemini API error: {exc}") from exc
            except Exception as exc:
                last_error = exc
                if attempt >= self.max_retries:
                    raise GeminiServiceError(
                        f"Unexpected Gemini service failure: {exc}"
                    ) from exc

            time.sleep(2 ** (attempt - 1))

        raise GeminiServiceError(
            f"Failed to obtain valid structured output from Gemini after {self.max_retries} attempts: {last_error}"
        )
