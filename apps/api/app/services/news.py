from __future__ import annotations

from datetime import UTC, datetime, timedelta
from functools import lru_cache
from urllib.parse import urlparse

import httpx
import yfinance as yf

from app.core.config import settings
from app.schemas.portfolio import NewsItem

STOPWORDS = {
    "a",
    "an",
    "and",
    "are",
    "at",
    "be",
    "for",
    "from",
    "how",
    "i",
    "if",
    "in",
    "is",
    "it",
    "latest",
    "me",
    "my",
    "of",
    "on",
    "or",
    "should",
    "the",
    "to",
    "what",
    "with",
}


def _preferred_domains() -> list[str]:
    return [domain.strip().lower() for domain in settings.news_preferred_domains.split(",") if domain.strip()]


def _normalized_subject(subject: str) -> str:
    normalized = subject.strip()
    if not normalized:
        raise ValueError("subject is required")
    return normalized


def _looks_like_ticker(subject: str) -> bool:
    stripped = "".join(ch for ch in subject if ch.isalpha())
    return 1 <= len(stripped) <= 5 and stripped.upper() == subject.upper().replace(".", "")


@lru_cache(maxsize=256)
def _resolve_company_name(subject: str) -> str | None:
    normalized = _normalized_subject(subject)
    if not _looks_like_ticker(normalized):
        return None

    try:
        info = yf.Ticker(normalized.upper()).info
    except Exception:
        return None

    for key in ("longName", "shortName", "displayName"):
        value = info.get(key)
        if isinstance(value, str) and value.strip():
            return value.strip()
    return None


def _subject_variants(subject: str) -> list[str]:
    normalized = _normalized_subject(subject)
    variants = [normalized.upper()] if _looks_like_ticker(normalized) else [normalized]

    company_name = _resolve_company_name(normalized)
    if company_name and company_name not in variants:
        variants.append(company_name)

    if normalized not in variants:
        variants.append(normalized)
    return variants


def _question_terms(question_context: str) -> list[str]:
    terms: list[str] = []
    for raw in question_context.replace("/", " ").replace("-", " ").split():
        token = raw.strip(" ,.!?;:()[]{}\"'").lower()
        if len(token) < 3 or token in STOPWORDS:
            continue
        if token not in terms:
            terms.append(token)
    return terms[:6]


def _build_exa_query(subject: str, question_context: str) -> str:
    variants = _subject_variants(subject)
    subject_clause = " OR ".join(f'"{variant}"' for variant in variants)
    question_terms = _question_terms(question_context)
    intent_clause = " ".join(question_terms)
    query = f"({subject_clause}) stock market news"
    if intent_clause:
        query = f"{query} {intent_clause}"
    return query


def _now_iso() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds").replace("+00:00", "Z")


def _start_date_iso(lookback_days: int) -> str:
    start = datetime.now(UTC) - timedelta(days=max(1, lookback_days))
    return start.isoformat(timespec="seconds").replace("+00:00", "Z")


def _coerce_string_list(value: object) -> list[str]:
    if isinstance(value, list):
        return [str(item).strip() for item in value if str(item).strip()]
    return []


def _extract_excerpt(result: dict) -> str | None:
    highlights = _coerce_string_list(result.get("highlights"))
    if highlights:
        excerpt = " ".join(highlights).strip()
        return excerpt[: settings.news_excerpt_max_characters] or None

    text = result.get("text")
    if isinstance(text, str) and text.strip():
        excerpt = " ".join(text.split())
        return excerpt[: settings.news_excerpt_max_characters] or None

    summary = result.get("summary")
    if isinstance(summary, str) and summary.strip():
        excerpt = " ".join(summary.split())
        return excerpt[: settings.news_excerpt_max_characters] or None

    return None


def _source_domain(url: str) -> str:
    return urlparse(url).netloc.lower().removeprefix("www.")


def _score_result(result: dict, subject: str, question_context: str) -> float:
    score = 0.0
    text_blob = " ".join(
        part
        for part in [
            str(result.get("title") or ""),
            str(result.get("text") or ""),
            " ".join(_coerce_string_list(result.get("highlights"))),
        ]
        if part
    ).lower()

    for variant in _subject_variants(subject):
        variant_lower = variant.lower()
        if variant_lower in text_blob:
            score += 3.0

    for term in _question_terms(question_context):
        if term in text_blob:
            score += 0.75

    domain = _source_domain(str(result.get("url") or ""))
    preferred_domains = _preferred_domains()
    if any(domain.endswith(preferred) for preferred in preferred_domains):
        score += 1.5

    published_at = str(result.get("publishedDate") or result.get("published_at") or "")
    if published_at:
        try:
            published = datetime.fromisoformat(published_at.replace("Z", "+00:00"))
            age_hours = max(1.0, (datetime.now(UTC) - published.astimezone(UTC)).total_seconds() / 3600)
            score += max(0.0, 2.0 - min(age_hours / 24.0, 2.0))
        except ValueError:
            pass

    provider_score = result.get("score")
    if isinstance(provider_score, (int, float)):
        score += float(provider_score)

    excerpt = _extract_excerpt(result)
    if excerpt:
        score += 1.0

    return round(score, 3)


def _dedupe_results(results: list[dict]) -> list[dict]:
    seen: set[str] = set()
    deduped: list[dict] = []
    for result in results:
        url = str(result.get("url") or "").strip()
        title = str(result.get("title") or "").strip().lower()
        key = url or title
        if not key or key in seen:
            continue
        seen.add(key)
        deduped.append(result)
    return deduped


def _fallback_news(subject: str, question_context: str) -> list[NewsItem]:
    context = question_context.strip() or f"latest news and sentiment for {subject.upper()}"
    return [
        NewsItem(
            title=f"{subject.upper()} local-dev news placeholder",
            source="local-dev",
            url="https://example.com",
            published_at=_now_iso(),
            excerpt=f"Configure EXA_API_KEY to retrieve evidence-backed article excerpts for: {context}",
            relevance_score=0.0,
        )
    ]


def _exa_request(query: str, question_context: str, lookback_days: int) -> list[dict]:
    response = httpx.post(
        f"{settings.exa_base_url.rstrip('/')}/search",
        headers={
            "x-api-key": settings.exa_api_key,
            "Content-Type": "application/json",
        },
        json={
            "query": query,
            "category": "news",
            "type": "auto",
            "numResults": settings.news_candidate_limit,
            "startPublishedDate": _start_date_iso(lookback_days),
            "endPublishedDate": _now_iso(),
            "contents": {
                "text": {
                    "maxCharacters": max(settings.news_excerpt_max_characters * 2, 1200),
                },
                "highlights": {
                    "query": question_context or query,
                    "numSentences": 4,
                },
            },
        },
        timeout=20,
    )
    response.raise_for_status()
    payload = response.json()
    return payload.get("results", [])


def search_news_evidence(
    subject: str,
    *,
    question_context: str = "",
    lookback_days: int | None = None,
) -> list[NewsItem]:
    normalized_subject = _normalized_subject(subject)
    if not settings.exa_api_key:
        return _fallback_news(normalized_subject, question_context)

    effective_lookback = lookback_days or settings.news_default_lookback_days
    query = _build_exa_query(normalized_subject, question_context)
    raw_results = _exa_request(query, question_context, effective_lookback)

    ranked: list[tuple[float, dict]] = []
    for result in _dedupe_results(raw_results):
        excerpt = _extract_excerpt(result)
        if not excerpt:
            continue
        score = _score_result(result, normalized_subject, question_context)
        if score <= 0:
            continue
        ranked.append((score, result))

    ranked.sort(key=lambda item: item[0], reverse=True)

    items: list[NewsItem] = []
    for score, result in ranked[: settings.news_return_limit]:
        items.append(
            NewsItem(
                title=str(result.get("title") or "Untitled"),
                source=_source_domain(str(result.get("url") or "")) or str(result.get("author") or "Unknown"),
                url=str(result.get("url") or ""),
                published_at=str(result.get("publishedDate") or result.get("published_at") or ""),
                excerpt=_extract_excerpt(result),
                relevance_score=score,
            )
        )

    if items:
        return items
    return _fallback_news(normalized_subject, question_context)


def search_latest_news(ticker: str) -> list[NewsItem]:
    return search_news_evidence(
        ticker,
        question_context=f"latest material company news and sentiment for {ticker.upper()}",
        lookback_days=settings.news_default_lookback_days,
    )
