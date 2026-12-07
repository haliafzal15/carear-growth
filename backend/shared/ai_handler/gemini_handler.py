import asyncio
import json
import logging
import re

import httpx

logger = logging.getLogger(__name__)

_GEMINI_API_BASE = "https://generativelanguage.googleapis.com/v1beta/models"
_THINK_BLOCK_RE = re.compile(r"<think>.*?</think>", re.DOTALL | re.IGNORECASE)
_SHARED_CLIENTS: dict[float, httpx.AsyncClient] = {}


def _get_shared_client(timeout: float) -> httpx.AsyncClient:
    """Reuse an AsyncClient per timeout to pool TCP/TLS connections across requests."""
    client = _SHARED_CLIENTS.get(timeout)
    if client is None or client.is_closed:
        client = httpx.AsyncClient(
            timeout=timeout,
            limits=httpx.Limits(max_connections=20, max_keepalive_connections=10),
        )
        _SHARED_CLIENTS[timeout] = client
    return client


class GeminiError(Exception):
    """Gemini request failed, returned empty content, or did not return valid JSON."""


class GeminiNonRetryableError(GeminiError):
    """Permanent Gemini failure (auth or bad request) where trying fallbacks won't help."""


class GeminiAuthError(GeminiNonRetryableError):
    """Authentication or permission failed on Gemini AI Studio."""


class GeminiBadRequestError(GeminiNonRetryableError):
    """Gemini rejected the request payload."""


class GeminiModelUnavailableError(GeminiError):
    """Specific model is unavailable, rate-limited, or overloaded; caller may try a fallback."""


def _parse_fallback_models(raw: str | list[str] | None) -> list[str]:
    if raw is None:
        return []
    items = raw.split(",") if isinstance(raw, str) else raw
    return [m.strip() for m in items if isinstance(m, str) and m.strip()]


def _extract_error_message(response: httpx.Response) -> str:
    try:
        body = response.json()
    except ValueError:
        body = None
    if isinstance(body, dict):
        err = body.get("error")
        if isinstance(err, dict):
            msg = str(err.get("message") or "").strip()
            if msg:
                return msg[:400]
    return (response.text or "").strip()[:400] or f"HTTP {response.status_code}"


def _extract_candidate_text(body: dict) -> str:
    candidates = body.get("candidates")
    if not isinstance(candidates, list) or not candidates or not isinstance(candidates[0], dict):
        raise GeminiError("Gemini returned no candidates.")
    candidate = candidates[0]
    content = candidate.get("content")
    if not isinstance(content, dict):
        finish_reason = candidate.get("finishReason")
        raise GeminiError(f"Gemini returned no content (finishReason={finish_reason})")
    parts = content.get("parts")
    if not isinstance(parts, list):
        return ""
    texts = [p.get("text", "") for p in parts if isinstance(p, dict) and isinstance(p.get("text"), str)]
    return "".join(texts)


class GeminiHandler:
    """Async client for Google Gemini AI Studio (`generateContent`) with model fallback."""

    def __init__(
        self,
        api_key: str | None = None,
        model: str | None = None,
        fallback_models: str | list[str] | None = None,
        timeout: float | None = None,
        transport: httpx.AsyncBaseTransport | None = None,
    ):
        if api_key is None or model is None or fallback_models is None or timeout is None:
            from backend.config import settings
        else:
            settings = None

        self.api_key = (api_key if api_key is not None else settings.gemini_ai_studio_key).strip()
        self.model = (model if model is not None else settings.gemini_model).strip()
        raw_fallbacks = fallback_models if fallback_models is not None else settings.gemini_fallback_models
        self.fallback_models = _parse_fallback_models(raw_fallbacks)
        self.timeout = float(timeout if timeout is not None else settings.gemini_timeout_seconds)
        self._transport = transport

    def _model_chain(self) -> list[str]:
        seen: set[str] = set()
        chain: list[str] = []
        for m in [self.model, *self.fallback_models]:
            if m and m not in seen:
                seen.add(m)
                chain.append(m)
        return chain

    async def generate_json(
        self,
        system: str,
        user: str,
        history: list[dict] | None = None,
        max_tokens: int = 6144,
        max_attempts: int = 2,
        plain_text_ok: bool = False,
    ) -> dict:
        if not self.api_key:
            raise GeminiAuthError("GEMINI_AI_STUDIO_KEY is not configured.")
        models = self._model_chain()
        if not models:
            raise GeminiBadRequestError("GEMINI_MODEL is not configured.")

        last_error: GeminiError | None = None
        for model_name in models:
            try:
                return await self._generate_with_retries(
                    model_name, system, user, history, max_tokens, max_attempts, plain_text_ok
                )
            except GeminiNonRetryableError:
                raise
            except GeminiError as exc:
                last_error = exc
                logger.warning("Gemini model %s failed (%s); trying next fallback if available.", model_name, exc)

        assert last_error is not None
        raise last_error

    async def _generate_with_retries(
        self,
        model_name: str,
        system: str,
        user: str,
        history: list[dict] | None,
        max_tokens: int,
        max_attempts: int,
        plain_text_ok: bool,
    ) -> dict:
        last_error: GeminiError | None = None
        for attempt in range(1, max_attempts + 1):
            try:
                return await self._generate_once(model_name, system, user, history, max_tokens, plain_text_ok)
            except (GeminiNonRetryableError, GeminiModelUnavailableError):
                raise
            except GeminiError as exc:
                last_error = exc
                if attempt < max_attempts:
                    await asyncio.sleep(0.5 * attempt)
        assert last_error is not None
        raise last_error

    async def _generate_once(
        self,
        model_name: str,
        system: str,
        user: str,
        history: list[dict] | None,
        max_tokens: int,
        plain_text_ok: bool,
    ) -> dict:
        contents: list[dict] = []
        for item in (history or [])[-10:]:
            role = item.get("role")
            content = item.get("content")
            if role in {"user", "assistant"} and content:
                gemini_role = "model" if role == "assistant" else "user"
                contents.append({"role": gemini_role, "parts": [{"text": str(content)}]})
        contents.append({"role": "user", "parts": [{"text": user}]})

        generation_config: dict = {
            "temperature": 0.1,
            "maxOutputTokens": max_tokens,
        }
        if not plain_text_ok:
            generation_config["responseMimeType"] = "application/json"

        payload = {
            "systemInstruction": {"parts": [{"text": system}]},
            "contents": contents,
            "generationConfig": generation_config,
        }
        headers = {
            "x-goog-api-key": self.api_key,
            "Content-Type": "application/json",
        }
        url = f"{_GEMINI_API_BASE}/{model_name}:generateContent"

        try:
            if self._transport is not None:
                async with httpx.AsyncClient(timeout=self.timeout, transport=self._transport) as client:
                    response = await client.post(url, json=payload, headers=headers)
            else:
                client = _get_shared_client(self.timeout)
                response = await client.post(url, json=payload, headers=headers)
        except httpx.HTTPError as exc:
            raise GeminiError(f"Gemini request failed for {model_name}: {exc}") from exc

        self._raise_for_status(model_name, response)

        try:
            body = response.json()
        except ValueError as exc:
            raise GeminiError("Gemini returned an invalid JSON response envelope.") from exc

        raw = _extract_candidate_text(body)
        cleaned = _THINK_BLOCK_RE.sub("", raw).strip()
        if not cleaned:
            raise GeminiError(f"Gemini model {model_name} returned an empty response.")
        return self._parse_json(cleaned, plain_text_ok)

    def _raise_for_status(self, model_name: str, response: httpx.Response) -> None:
        status_code = response.status_code
        if status_code < 400:
            return
        detail = _extract_error_message(response)
        if status_code in (401, 403):
            raise GeminiAuthError(f"Gemini authentication failed (HTTP {status_code}): {detail}")
        if status_code in (404, 429, 503):
            raise GeminiModelUnavailableError(f"Gemini model {model_name} unavailable (HTTP {status_code}): {detail}")
        if status_code in (400, 422):
            raise GeminiBadRequestError(f"Gemini rejected request (HTTP {status_code}): {detail}")
        if status_code >= 500 or status_code == 408:
            raise GeminiError(f"Gemini returned HTTP {status_code}: {detail}")
        raise GeminiNonRetryableError(f"Gemini returned HTTP {status_code}: {detail}")

    @staticmethod
    def _parse_json(content: str, plain_text_ok: bool = False) -> dict:
        text = _THINK_BLOCK_RE.sub("", content).strip()

        for match in re.finditer(r"```(?:json)?\s*(\{.*?\})\s*```", text, re.DOTALL):
            parsed = GeminiHandler._loads_object(match.group(1))
            if parsed is not None:
                return parsed

        fenced_open = re.search(r"```(?:json)?\s*(\{.*)", text, re.DOTALL)
        if fenced_open:
            text = fenced_open.group(1)

        start = text.find("{")
        if start >= 0:
            text = text[start:]
        parsed = GeminiHandler._loads_object(text)
        if parsed is not None:
            return parsed
        repaired = GeminiHandler._repair_truncated_json(text)
        if repaired is not None:
            return repaired
        if plain_text_ok and start < 0:
            return {"on_topic": True, "reply": _THINK_BLOCK_RE.sub("", content).strip(), "table": None}
        raise GeminiError(f"Gemini did not return JSON: {text[:400]}")

    @staticmethod
    def _loads_object(text: str) -> dict | None:
        try:
            parsed = json.loads(text)
        except json.JSONDecodeError:
            return None
        return parsed if isinstance(parsed, dict) else None

    @staticmethod
    def _repair_truncated_json(text: str) -> dict | None:
        in_string = False
        escape = False
        stack: list[str] = []
        cut = len(text)
        for i, ch in enumerate(text):
            if in_string:
                if escape:
                    escape = False
                    continue
                if ch == "\\":
                    escape = True
                    continue
                if ch == '"':
                    in_string = False
                continue
            if ch == '"':
                in_string = True
                continue
            if ch == "{":
                stack.append("}")
            elif ch == "[":
                stack.append("]")
            elif ch in "}]":
                if stack and stack[-1] == ch:
                    stack.pop()
                    if not stack:
                        cut = i + 1
                        break
                else:
                    cut = i
                    break

        candidate = text[:cut]
        if in_string:
            if candidate.endswith("\\") and not candidate.endswith("\\\\"):
                candidate = candidate[:-1]
            candidate += '"'

        stripped = candidate.rstrip()
        if stripped.endswith(","):
            candidate = stripped[:-1]
        elif stripped.endswith(":"):
            candidate = stripped + " null"

        closer_stack: list[str] = []
        in_string = False
        escape = False
        for ch in candidate:
            if in_string:
                if escape:
                    escape = False
                    continue
                if ch == "\\":
                    escape = True
                    continue
                if ch == '"':
                    in_string = False
                continue
            if ch == '"':
                in_string = True
            elif ch == "{":
                closer_stack.append("}")
            elif ch == "[":
                closer_stack.append("]")
            elif ch in "}]" and closer_stack and closer_stack[-1] == ch:
                closer_stack.pop()
        while closer_stack:
            candidate += closer_stack.pop()

        parsed = GeminiHandler._loads_object(candidate)
        if parsed is None:
            return None
        table = parsed.get("table")
        if isinstance(table, dict) and isinstance(table.get("rows"), list) and table["rows"]:
            last = table["rows"][-1]
            headers = table.get("headers")
            header_n = len(headers) if isinstance(headers, list) else 0
            if isinstance(last, list) and header_n and len(last) < header_n and len(table["rows"]) > 1:
                table["rows"] = table["rows"][:-1]
        return parsed
