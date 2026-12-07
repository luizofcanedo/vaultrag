"""Pluggable LLM provider adapters with zero-key local grounded synthesis."""

import re
from dataclasses import dataclass

import httpx

from app.config import get_settings
from app.services.embeddings import estimate_token_count, extract_keywords
from app.services.retrieval import RetrievedChunk

# Pricing per 1M tokens (USD): (input_per_1m, output_per_1m)
MODEL_PRICING_PER_1M: dict[str, tuple[float, float]] = {
    "vaultrag-local-v1": (0.05, 0.15),  # Nominal local compute tracking
    "gpt-4o-mini": (0.15, 0.60),
    "gpt-4o": (2.50, 10.00),
    "claude-3-5-haiku-latest": (0.80, 4.00),
    "claude-3-5-sonnet-latest": (3.00, 15.00),
    "gemini-2.5-flash": (0.15, 0.60),
    "gemini-2.5-pro": (1.25, 10.00),
}

PROVIDER_CATALOG = [
    {
        "provider": "local-grounded",
        "label": "Local Grounded (Zero-Key)",
        "models": ["vaultrag-local-v1"],
        "note": "Runs 100% locally with zero API keys using extractive grounded synthesis and strict inline citations.",
    },
    {
        "provider": "openai",
        "label": "OpenAI",
        "models": ["gpt-4o-mini", "gpt-4o"],
        "note": "Requires OPENAI_API_KEY in environment.",
    },
    {
        "provider": "anthropic",
        "label": "Anthropic Claude",
        "models": ["claude-3-5-haiku-latest", "claude-3-5-sonnet-latest"],
        "note": "Requires ANTHROPIC_API_KEY in environment.",
    },
    {
        "provider": "gemini",
        "label": "Google Gemini",
        "models": ["gemini-2.5-flash", "gemini-2.5-pro"],
        "note": "Requires GEMINI_API_KEY in environment.",
    },
]

_SYSTEM_PROMPT = (
    "You are VaultRAG, a secure enterprise knowledge assistant for Northstar Manufacturing. "
    "Answer the user's question using ONLY the numbered authorized excerpts provided below. "
    "Every factual claim MUST include an inline numeric citation matching the excerpt index, such as [1] or [2]. "
    "Do not speculate, extrapolate, or use outside knowledge. "
    "If the excerpts do not contain enough information to answer the question accurately, reply exactly with: "
    "'No authorized documentation found covering this topic.' "
    "Keep the answer concise, structured, and executive-ready."
)


@dataclass
class LLMGenerationResult:
    answer: str
    prompt_tokens: int
    completion_tokens: int
    total_tokens: int
    estimated_cost_usd: float


def get_available_providers() -> list[dict]:
    settings = get_settings()
    key_map = {
        "local-grounded": True,
        "openai": bool(settings.openai_api_key.strip()),
        "anthropic": bool(settings.anthropic_api_key.strip()),
        "gemini": bool(settings.gemini_api_key.strip()),
    }
    return [
        {
            **entry,
            "configured": key_map[entry["provider"]],
        }
        for entry in PROVIDER_CATALOG
    ]


def is_provider_configured(provider: str) -> bool:
    settings = get_settings()
    if provider == "local-grounded":
        return True
    if provider == "openai":
        return bool(settings.openai_api_key.strip())
    if provider == "anthropic":
        return bool(settings.anthropic_api_key.strip())
    if provider == "gemini":
        return bool(settings.gemini_api_key.strip())
    return False


def estimate_cost_usd(model_name: str, prompt_tokens: int, completion_tokens: int) -> float:
    in_rate, out_rate = MODEL_PRICING_PER_1M.get(model_name, (0.20, 0.60))
    cost = (prompt_tokens / 1_000_000.0) * in_rate + (completion_tokens / 1_000_000.0) * out_rate
    return round(cost, 6)


def _format_context_block(chunks: list[RetrievedChunk]) -> str:
    blocks = []
    for idx, ch in enumerate(chunks, start=1):
        blocks.append(
            f"[{idx}] Document: {ch.document_title} ({ch.filename}) | "
            f"Department: {ch.department} | Section: {ch.section_label}\n"
            f"{ch.content}"
        )
    return "\n\n".join(blocks)


def _split_sentences(text: str) -> list[str]:
    # Clean markdown bullets and split into coherent sentences
    cleaned = re.sub(r"\s+", " ", text).strip()
    parts = re.split(r"(?<=[.!?])\s+(?=[A-Z0-9•\-*])", cleaned)
    return [p.strip(" -•*") for p in parts if len(p.strip()) >= 20]


def _synthesize_local_grounded(
    query: str, chunks: list[RetrievedChunk], model_name: str
) -> LLMGenerationResult:
    """Zero-API-key grounded extractive synthesizer with exact inline citations."""
    query_kw = set(extract_keywords(query))
    context_text = _format_context_block(chunks)
    prompt_tokens = estimate_token_count(_SYSTEM_PROMPT + "\n" + context_text + "\n" + query)

    bullet_lines: list[str] = []
    used_sentences: set[str] = set()

    for idx, ch in enumerate(chunks[:4], start=1):
        sentences = _split_sentences(ch.content)
        if not sentences:
            snippet = ch.content.strip()[:260]
            bullet_lines.append(f"- {snippet} [{idx}]")
            continue

        # Score sentences by overlap with query terms + position preference
        ranked_sents = []
        for pos, sent in enumerate(sentences):
            sent_kw = set(extract_keywords(sent))
            overlap = len(query_kw & sent_kw)
            score = overlap * 2.0 + (0.3 if pos == 0 else 0.0)
            ranked_sents.append((score, pos, sent))

        ranked_sents.sort(key=lambda t: (-t[0], t[1]))
        selected = [s for _, _, s in ranked_sents[:2] if s not in used_sentences]
        if not selected:
            selected = [sentences[0]]

        for s in selected:
            used_sentences.add(s)
        combined = " ".join(selected)
        bullet_lines.append(f"- **{ch.document_title} ({ch.section_label}):** {combined} [{idx}]")

    lead_doc = chunks[0]
    answer_parts = [
        f"Based on authorized Northstar Manufacturing documentation (primarily **{lead_doc.document_title}** [1]):",
        "",
        *bullet_lines,
    ]
    answer = "\n".join(answer_parts)

    completion_tokens = estimate_token_count(answer)
    total_tokens = prompt_tokens + completion_tokens
    cost = estimate_cost_usd(model_name, prompt_tokens, completion_tokens)
    return LLMGenerationResult(
        answer=answer,
        prompt_tokens=prompt_tokens,
        completion_tokens=completion_tokens,
        total_tokens=total_tokens,
        estimated_cost_usd=cost,
    )


async def _call_openai(
    query: str, chunks: list[RetrievedChunk], model_name: str, temperature: float, max_tokens: int
) -> LLMGenerationResult:
    settings = get_settings()
    context = _format_context_block(chunks)
    user_msg = f"Authorized Excerpts:\n{context}\n\nQuestion: {query}"

    async with httpx.AsyncClient(timeout=30.0) as client:
        resp = await client.post(
            "https://api.openai.com/v1/chat/completions",
            headers={
                "Authorization": f"Bearer {settings.openai_api_key}",
                "Content-Type": "application/json",
            },
            json={
                "model": model_name,
                "temperature": temperature,
                "max_tokens": max_tokens,
                "messages": [
                    {"role": "system", "content": _SYSTEM_PROMPT},
                    {"role": "user", "content": user_msg},
                ],
            },
        )
        resp.raise_for_status()
        data = resp.json()

    answer = data["choices"][0]["message"]["content"].strip()
    usage = data.get("usage", {})
    prompt_tokens = int(usage.get("prompt_tokens", estimate_token_count(_SYSTEM_PROMPT + user_msg)))
    completion_tokens = int(usage.get("completion_tokens", estimate_token_count(answer)))
    total_tokens = prompt_tokens + completion_tokens
    return LLMGenerationResult(
        answer=answer,
        prompt_tokens=prompt_tokens,
        completion_tokens=completion_tokens,
        total_tokens=total_tokens,
        estimated_cost_usd=estimate_cost_usd(model_name, prompt_tokens, completion_tokens),
    )


async def _call_anthropic(
    query: str, chunks: list[RetrievedChunk], model_name: str, temperature: float, max_tokens: int
) -> LLMGenerationResult:
    settings = get_settings()
    context = _format_context_block(chunks)
    user_msg = f"Authorized Excerpts:\n{context}\n\nQuestion: {query}"

    async with httpx.AsyncClient(timeout=30.0) as client:
        resp = await client.post(
            "https://api.anthropic.com/v1/messages",
            headers={
                "x-api-key": settings.anthropic_api_key,
                "anthropic-version": "2023-06-01",
                "Content-Type": "application/json",
            },
            json={
                "model": model_name,
                "system": _SYSTEM_PROMPT,
                "temperature": temperature,
                "max_tokens": max_tokens,
                "messages": [{"role": "user", "content": user_msg}],
            },
        )
        resp.raise_for_status()
        data = resp.json()

    text_blocks = [b.get("text", "") for b in data.get("content", []) if b.get("type") == "text"]
    answer = "\n".join(text_blocks).strip()
    usage = data.get("usage", {})
    prompt_tokens = int(usage.get("input_tokens", estimate_token_count(_SYSTEM_PROMPT + user_msg)))
    completion_tokens = int(usage.get("output_tokens", estimate_token_count(answer)))
    total_tokens = prompt_tokens + completion_tokens
    return LLMGenerationResult(
        answer=answer,
        prompt_tokens=prompt_tokens,
        completion_tokens=completion_tokens,
        total_tokens=total_tokens,
        estimated_cost_usd=estimate_cost_usd(model_name, prompt_tokens, completion_tokens),
    )


async def _call_gemini(
    query: str, chunks: list[RetrievedChunk], model_name: str, temperature: float, max_tokens: int
) -> LLMGenerationResult:
    settings = get_settings()
    context = _format_context_block(chunks)
    user_msg = f"Authorized Excerpts:\n{context}\n\nQuestion: {query}"

    url = (
        f"https://generativelanguage.googleapis.com/v1beta/models/"
        f"{model_name}:generateContent"
    )
    async with httpx.AsyncClient(timeout=30.0) as client:
        resp = await client.post(
            url,
            headers={
                "x-goog-api-key": settings.gemini_api_key,
                "Content-Type": "application/json",
            },
            json={
                "systemInstruction": {"parts": [{"text": _SYSTEM_PROMPT}]},
                "contents": [{"role": "user", "parts": [{"text": user_msg}]}],
                "generationConfig": {
                    "temperature": temperature,
                    "maxOutputTokens": max_tokens,
                },
            },
        )
        resp.raise_for_status()
        data = resp.json()

    candidates = data.get("candidates", [])
    parts = candidates[0]["content"]["parts"] if candidates else []
    answer = "".join(p.get("text", "") for p in parts).strip()
    usage = data.get("usageMetadata", {})
    prompt_tokens = int(
        usage.get("promptTokenCount", estimate_token_count(_SYSTEM_PROMPT + user_msg))
    )
    completion_tokens = int(
        usage.get("candidatesTokenCount", estimate_token_count(answer))
    )
    total_tokens = prompt_tokens + completion_tokens
    return LLMGenerationResult(
        answer=answer,
        prompt_tokens=prompt_tokens,
        completion_tokens=completion_tokens,
        total_tokens=total_tokens,
        estimated_cost_usd=estimate_cost_usd(model_name, prompt_tokens, completion_tokens),
    )


async def generate_grounded_answer(
    *,
    provider: str,
    model_name: str,
    temperature: float,
    max_tokens: int,
    query: str,
    chunks: list[RetrievedChunk],
) -> LLMGenerationResult:
    """Route generation to the active configured LLM adapter."""
    if provider == "openai" and is_provider_configured("openai"):
        return await _call_openai(query, chunks, model_name, temperature, max_tokens)
    if provider == "anthropic" and is_provider_configured("anthropic"):
        return await _call_anthropic(query, chunks, model_name, temperature, max_tokens)
    if provider == "gemini" and is_provider_configured("gemini"):
        return await _call_gemini(query, chunks, model_name, temperature, max_tokens)

    # Default or fallback when provider is local-grounded
    return _synthesize_local_grounded(query, chunks, model_name)
