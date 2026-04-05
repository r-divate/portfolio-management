from __future__ import annotations

import asyncio
from dataclasses import dataclass, field
from functools import lru_cache
from time import perf_counter
from typing import Any, AsyncIterator, Literal

from pydantic import BaseModel, Field
from pydantic_ai import Agent, RunContext
from pydantic_ai.exceptions import ModelHTTPError
from pydantic_ai.messages import FinalResultEvent, FunctionToolCallEvent, FunctionToolResultEvent
from pydantic_ai.models.groq import GroqModel
from pydantic_ai.providers.groq import GroqProvider
from pydantic_ai.settings import ModelSettings

from app.core.config import settings
from app.core.observability import (
    capture_content_enabled,
    current_trace_id,
    flush_traces,
    observability_active,
    record_event,
    run_in_span,
    run_in_span_async,
    set_trace_identity,
)
from app.schemas.portfolio import CitationOut, OptionChainOut
from app.services.market import fetch_market_context
from app.services.news import search_news_evidence
from app.services.options import fetch_options_chain, rank_strategy_candidates
from app.services.repository import get_holding_repository

PROMPT_VERSION = "v2_flexible_tool_selecting_chat"
MAX_HISTORY_MESSAGES = 12
STRUCTURED_OUTPUT_REPAIR_NOTICE = (
    "\n\nIMPORTANT OUTPUT REQUIREMENT:\n"
    "Your final response must be emitted as the final_result structured output only.\n"
    "Do not put prose directly into tool arguments unless it is inside valid JSON.\n"
    "Return a valid JSON object with exactly this shape:\n"
    '{"reply":"<string>","citation_ids":["<citation_id>"]}\n'
    "Do not wrap the JSON in markdown. Do not add commentary outside that JSON object."
)


class ChatTurn(BaseModel):
    role: Literal["user", "assistant"]
    content: str = Field(min_length=1)


class AgentChatStructuredOut(BaseModel):
    reply: str = Field(min_length=1)
    citation_ids: list[str] = Field(default_factory=list)


class MarketContextToolOut(BaseModel):
    ticker: str
    last_price: float
    rsi_14: float | None = None
    ma_20: float | None = None
    ma_50: float | None = None
    citation_id: str


class NewsToolItemOut(BaseModel):
    title: str
    source: str
    url: str
    published_at: str
    excerpt: str | None = None
    relevance_score: float | None = None
    citation_id: str


@dataclass
class ToolAudit:
    citations: dict[str, CitationOut] = field(default_factory=dict)
    tools_used: list[str] = field(default_factory=list)
    portfolio_cache: dict[str, dict] = field(default_factory=dict)
    market_cache: dict[str, MarketContextToolOut] = field(default_factory=dict)
    news_cache: dict[str, list[NewsToolItemOut]] = field(default_factory=dict)
    options_cache: dict[str, OptionChainOut] = field(default_factory=dict)
    model_tool_calls: list[dict[str, Any]] = field(default_factory=list)
    model_tool_results: list[dict[str, Any]] = field(default_factory=list)
    tool_executions: list[dict[str, Any]] = field(default_factory=list)
    agent_run_id: str | None = None
    final_reply: str | None = None
    final_citation_ids: list[str] = field(default_factory=list)

    def mark_tool_used(self, tool_name: str) -> None:
        if tool_name not in self.tools_used:
            self.tools_used.append(tool_name)

    def register_citation(self, citation: CitationOut) -> None:
        self.citations[citation.id] = citation

    def log_model_tool_call(self, payload: dict[str, Any]) -> None:
        self.model_tool_calls.append(payload)

    def log_model_tool_result(self, payload: dict[str, Any]) -> None:
        self.model_tool_results.append(payload)

    def log_tool_execution(self, payload: dict[str, Any]) -> None:
        self.tool_executions.append(payload)


@dataclass
class AgentDeps:
    user_id: str
    session_id: str | None
    history: list[ChatTurn]
    tool_audit: ToolAudit


@dataclass(frozen=True)
class AgentReasoningResult:
    reply: str
    citations: list[CitationOut]
    tools_used: list[str]
    agent_run_id: str | None
    reasoning_source: Literal["groq_gpt_oss_120b", "fallback_deterministic"]
    model_id: str
    prompt_version: str
    fallback_reason: str | None = None


@dataclass(frozen=True)
class AgentStreamEvent:
    event: Literal["status", "answer", "final", "error", "done"]
    data: dict[str, Any]


def _normalized_groq_base_url(base_url: str) -> str:
    normalized = base_url.rstrip("/")
    if normalized.endswith("/openai/v1"):
        return normalized[: -len("/openai/v1")]
    return normalized


def _format_price(value: float | None) -> str:
    if value is None:
        return "n/a"
    return f"{value:.2f}"


def _normalize_ticker(value: str | None) -> str | None:
    if value is None:
        return None
    normalized = value.strip().upper()
    return normalized or None


def _citation_subject_key(value: str) -> str:
    cleaned = "".join(ch if ch.isalnum() else "_" for ch in value.strip().upper())
    while "__" in cleaned:
        cleaned = cleaned.replace("__", "_")
    return cleaned.strip("_") or "UNKNOWN"


def _serialize_for_observability(value: Any) -> Any:
    if isinstance(value, BaseModel):
        return {key: _serialize_for_observability(val) for key, val in value.model_dump().items()}
    if isinstance(value, dict):
        return {str(key): _serialize_for_observability(val) for key, val in value.items()}
    if isinstance(value, list | tuple):
        return [_serialize_for_observability(item) for item in value]
    return value


def _record_tool_execution(
    deps: AgentDeps,
    *,
    tool_name: str,
    tool_args: dict[str, Any],
    result: Any = None,
    cached: bool,
    started_at: float,
    error: str | None = None,
) -> None:
    payload = {
        "tool_name": tool_name,
        "tool_args": _serialize_for_observability(tool_args),
        "result": _serialize_for_observability(result),
        "cached": cached,
        "duration_ms": round((perf_counter() - started_at) * 1000, 2),
        "error": error,
    }
    deps.tool_audit.log_tool_execution(payload)
    if observability_active():
        record_event("agent.tool.execution", **payload)


def _extract_tool_args(event: FunctionToolCallEvent) -> Any:
    try:
        return event.part.args_as_dict()
    except Exception:
        try:
            return event.part.args_as_json_str()
        except Exception:
            return "<unavailable>"


async def _log_agent_events(ctx: RunContext[AgentDeps], events) -> None:
    async for event in events:
        if isinstance(event, FunctionToolCallEvent):
            payload = {
                "tool_call_id": event.tool_call_id,
                "tool_name": event.part.tool_name,
                "args": _serialize_for_observability(_extract_tool_args(event)),
                "args_valid": event.args_valid,
            }
            ctx.deps.tool_audit.log_model_tool_call(payload)
            if observability_active():
                record_event("agent.model.tool_call", **payload)
        elif isinstance(event, FunctionToolResultEvent):
            payload = {
                "tool_call_id": event.tool_call_id,
                "result": _serialize_for_observability(event.result.content),
                "follow_up_content": _serialize_for_observability(event.content),
            }
            ctx.deps.tool_audit.log_model_tool_result(payload)
            if observability_active():
                record_event("agent.model.tool_result", **payload)
        elif isinstance(event, FinalResultEvent) and observability_active():
            record_event(
                "agent.model.final_result",
                tool_name=event.tool_name,
                tool_call_id=event.tool_call_id,
            )


def _portfolio_snapshot(user_id: str, ticker: str | None = None) -> dict:
    repo = get_holding_repository()
    holdings = repo.list(user_id)

    normalized_ticker = _normalize_ticker(ticker)
    filtered = [row for row in holdings if normalized_ticker is None or row.ticker.upper() == normalized_ticker]

    ticker_shares = sum(row.shares for row in filtered)
    weighted_cost = sum(row.shares * row.avg_cost_basis for row in filtered)
    avg_cost = (weighted_cost / ticker_shares) if ticker_shares > 0 else None

    return {
        "ticker": normalized_ticker,
        "positions_count": len(holdings),
        "filtered_positions_count": len(filtered),
        "ticker_shares": ticker_shares,
        "ticker_avg_cost_basis": avg_cost,
        "positions": [
            {
                "ticker": row.ticker,
                "shares": row.shares,
                "avg_cost_basis": row.avg_cost_basis,
            }
            for row in filtered
        ],
    }


def _trim_history(history: list[ChatTurn]) -> list[ChatTurn]:
    if len(history) <= MAX_HISTORY_MESSAGES:
        return history
    return history[-MAX_HISTORY_MESSAGES:]


def _format_history(history: list[ChatTurn]) -> str:
    if not history:
        return "No prior conversation in this session."

    lines: list[str] = []
    for turn in _trim_history(history):
        speaker = "User" if turn.role == "user" else "Assistant"
        lines.append(f"{speaker}: {turn.content}")
    return "\n".join(lines)


def _sanitize_citation_ids(citation_ids: list[str], audit: ToolAudit) -> list[CitationOut]:
    seen: set[str] = set()
    citations: list[CitationOut] = []

    for citation_id in citation_ids:
        if citation_id in seen:
            continue
        citation = audit.citations.get(citation_id)
        if citation is None:
            continue
        seen.add(citation_id)
        citations.append(citation)

    return citations


def _build_user_prompt(user_prompt: str, history: list[ChatTurn]) -> str:
    return (
        "Conversation history:\n"
        f"{_format_history(history)}\n\n"
        f"Current user message: {user_prompt}"
    )


def _looks_like_structured_output_error(exc: Exception) -> bool:
    message = str(exc)
    lowered = message.lower()
    return (
        "json_invalid" in lowered
        or "invalid json" in lowered
        or "validation error" in lowered
        or "final_result" in lowered
    )


def _build_fallback_reply(user_prompt: str) -> str:
    return (
        "The reasoning model is unavailable right now, so I can't give a reliable conversational analysis. "
        f"Please retry your question: {user_prompt}."
    )


def _build_reasoning_result(raw: AgentChatStructuredOut, deps: AgentDeps) -> AgentReasoningResult:
    citations = _sanitize_citation_ids(raw.citation_ids, deps.tool_audit)
    return AgentReasoningResult(
        reply=raw.reply,
        citations=citations,
        tools_used=list(deps.tool_audit.tools_used),
        agent_run_id=deps.tool_audit.agent_run_id,
        reasoning_source="groq_gpt_oss_120b",
        model_id=settings.groq_model,
        prompt_version=PROMPT_VERSION,
        fallback_reason=None,
    )


def _stream_final_payload(result: AgentReasoningResult) -> dict[str, Any]:
    return {
        "reply": result.reply,
        "citations": [citation.model_dump() for citation in result.citations],
        "tools_used": result.tools_used,
        "agent_run_id": result.agent_run_id,
        "reasoning_source": result.reasoning_source,
        "model_id": result.model_id,
        "prompt_version": result.prompt_version,
        "fallback_reason": result.fallback_reason,
    }


def _all_citations(audit: ToolAudit) -> list[CitationOut]:
    return list(audit.citations.values())


def _extract_run_id_from_messages(messages: list[Any]) -> str | None:
    for message in reversed(messages):
        run_id = getattr(message, "run_id", None)
        if isinstance(run_id, str) and run_id:
            return run_id
    return None


@lru_cache(maxsize=1)
def _get_groq_agent() -> Agent[AgentDeps, AgentChatStructuredOut]:
    normalized_base_url = _normalized_groq_base_url(settings.groq_base_url)
    provider = GroqProvider(api_key=settings.groq_api_key, base_url=normalized_base_url)
    model = GroqModel(settings.groq_model, provider=provider)

    agent = Agent[AgentDeps, AgentChatStructuredOut](
        model=model,
        deps_type=AgentDeps,
        output_type=AgentChatStructuredOut,
        retries=settings.agent_max_retries,
        tool_timeout=float(settings.agent_timeout_seconds),
        instructions=(
            "You are WealthAI's portfolio assistant. "
            "Respond conversationally and naturally. "
            "Only call the tools you actually need for the user's question. "
            "Do not fetch market technicals for sentiment-only or news-only questions. "
            "Use portfolio data only when the user is asking about their holdings, exposure, cost basis, or portfolio-specific advice. "
            "For company/news/sentiment questions, prefer the search_news_evidence tool because it returns excerpt-backed articles. "
            "For options questions, use fetch_options_chain_data to inspect live contracts, greeks, implied volatility, and strategy candidates. "
            "Covered calls require at least 100 owned shares per contract. Cash-secured puts require available cash to secure assignment. "
            "If options data is marked delayed, say so clearly before making a price-sensitive recommendation. "
            "Use recent conversation history to resolve follow-up references like 'it', 'them', or 'what about now'. "
            "If you rely on external facts from tools, return only the citation_ids that you actually used in the answer. "
            "Do not force BUY/SELL/HOLD sections unless the user explicitly asks for that kind of advice. "
            "Your final output must strictly conform to the structured output schema."
        ),
    )

    @agent.tool(name="get_portfolio_data")
    def get_portfolio_data(ctx: RunContext[AgentDeps], ticker: str | None = None) -> dict:
        """Return the user's holdings, optionally filtered to a ticker."""
        normalized_ticker = _normalize_ticker(ticker)
        cache_key = normalized_ticker or "__all__"
        started_at = perf_counter()
        tool_args = {"ticker": normalized_ticker}

        ctx.deps.tool_audit.mark_tool_used("get_portfolio_data")
        def _execute() -> dict:
            cached = ctx.deps.tool_audit.portfolio_cache.get(cache_key)
            if cached is not None:
                _record_tool_execution(
                    ctx.deps,
                    tool_name="get_portfolio_data",
                    tool_args=tool_args,
                    result=cached,
                    cached=True,
                    started_at=started_at,
                )
                return cached
            try:
                snapshot = _portfolio_snapshot(ctx.deps.user_id, normalized_ticker)
                ctx.deps.tool_audit.portfolio_cache[cache_key] = snapshot
                _record_tool_execution(
                    ctx.deps,
                    tool_name="get_portfolio_data",
                    tool_args=tool_args,
                    result=snapshot,
                    cached=False,
                    started_at=started_at,
                )
                return snapshot
            except Exception as exc:
                _record_tool_execution(
                    ctx.deps,
                    tool_name="get_portfolio_data",
                    tool_args=tool_args,
                    cached=False,
                    started_at=started_at,
                    error=str(exc),
                )
                raise
        return run_in_span(
            "get_portfolio_data",
            _execute,
            span_type="tool",
            metadata={"user_id": ctx.deps.user_id, **tool_args},
        )

    @agent.tool(name="fetch_market_context")
    def fetch_market_context_tool(ctx: RunContext[AgentDeps], ticker: str) -> dict:
        """Return current price and technical indicators for a ticker."""
        normalized_ticker = _normalize_ticker(ticker)
        if normalized_ticker is None:
            raise ValueError("ticker is required")
        started_at = perf_counter()
        tool_args = {"ticker": normalized_ticker}

        ctx.deps.tool_audit.mark_tool_used("fetch_market_context")
        def _execute() -> dict:
            cached = ctx.deps.tool_audit.market_cache.get(normalized_ticker)
            if cached is not None:
                _record_tool_execution(
                    ctx.deps,
                    tool_name="fetch_market_context",
                    tool_args=tool_args,
                    result=cached.model_dump(),
                    cached=True,
                    started_at=started_at,
                )
                return cached.model_dump()
            try:
                market = fetch_market_context(normalized_ticker)
                citation_id = f"market:{normalized_ticker}"
                tool_payload = MarketContextToolOut(
                    ticker=market.ticker,
                    last_price=market.last_price,
                    rsi_14=market.rsi_14,
                    ma_20=market.ma_20,
                    ma_50=market.ma_50,
                    citation_id=citation_id,
                )
                ctx.deps.tool_audit.market_cache[normalized_ticker] = tool_payload
                ctx.deps.tool_audit.register_citation(
                    CitationOut(
                        id=citation_id,
                        kind="market",
                        label=(
                            f"{market.ticker} market snapshot: "
                            f"price {_format_price(market.last_price)}, "
                            f"RSI(14) {_format_price(market.rsi_14)}, "
                            f"MA20 {_format_price(market.ma_20)}, "
                            f"MA50 {_format_price(market.ma_50)}"
                        ),
                        source="yfinance",
                    )
                )
                _record_tool_execution(
                    ctx.deps,
                    tool_name="fetch_market_context",
                    tool_args=tool_args,
                    result=tool_payload.model_dump(),
                    cached=False,
                    started_at=started_at,
                )
                return tool_payload.model_dump()
            except Exception as exc:
                _record_tool_execution(
                    ctx.deps,
                    tool_name="fetch_market_context",
                    tool_args=tool_args,
                    cached=False,
                    started_at=started_at,
                    error=str(exc),
                )
                raise
        return run_in_span("fetch_market_context", _execute, span_type="tool", metadata=tool_args)

    @agent.tool(name="search_news_evidence")
    def search_news_evidence_tool(
        ctx: RunContext[AgentDeps],
        subject: str,
        question_context: str | None = None,
        lookback_days: int = 7,
    ) -> list[dict]:
        """Return recent, excerpt-backed news evidence for a company or ticker."""
        normalized_subject = _normalize_ticker(subject) or subject.strip()
        if not normalized_subject:
            raise ValueError("subject is required")
        started_at = perf_counter()
        tool_args = {
            "subject": normalized_subject,
            "question_context": question_context,
            "lookback_days": lookback_days,
        }

        citation_subject_key = _citation_subject_key(normalized_subject)
        cache_key = f"{citation_subject_key}|{(question_context or '').strip().lower()}|{lookback_days}"
        ctx.deps.tool_audit.mark_tool_used("search_news_evidence")
        def _execute() -> list[dict]:
            cached = ctx.deps.tool_audit.news_cache.get(cache_key)
            if cached is not None:
                _record_tool_execution(
                    ctx.deps,
                    tool_name="search_news_evidence",
                    tool_args=tool_args,
                    result=[item.model_dump() for item in cached],
                    cached=True,
                    started_at=started_at,
                )
                return [item.model_dump() for item in cached]
            try:
                items = search_news_evidence(
                    normalized_subject,
                    question_context=question_context or "",
                    lookback_days=lookback_days,
                )
                tool_items: list[NewsToolItemOut] = []
                for index, item in enumerate(items, start=1):
                    citation_id = f"news:{citation_subject_key}:{index}"
                    tool_item = NewsToolItemOut(
                        title=item.title,
                        source=item.source,
                        url=item.url,
                        published_at=item.published_at,
                        excerpt=item.excerpt,
                        relevance_score=item.relevance_score,
                        citation_id=citation_id,
                    )
                    tool_items.append(tool_item)
                    ctx.deps.tool_audit.register_citation(
                        CitationOut(
                            id=citation_id,
                            kind="news",
                            label=item.title,
                            source=item.source,
                            url=item.url or None,
                            published_at=item.published_at or None,
                            excerpt=item.excerpt,
                        )
                    )

                ctx.deps.tool_audit.news_cache[cache_key] = tool_items
                result_payload = [item.model_dump() for item in tool_items]
                _record_tool_execution(
                    ctx.deps,
                    tool_name="search_news_evidence",
                    tool_args=tool_args,
                    result=result_payload,
                    cached=False,
                    started_at=started_at,
                )
                return result_payload
            except Exception as exc:
                _record_tool_execution(
                    ctx.deps,
                    tool_name="search_news_evidence",
                    tool_args=tool_args,
                    cached=False,
                    started_at=started_at,
                    error=str(exc),
                )
                raise
        return run_in_span("search_news_evidence", _execute, span_type="tool", metadata=tool_args)

    @agent.tool(name="fetch_options_chain_data")
    def fetch_options_chain_data_tool(
        ctx: RunContext[AgentDeps],
        ticker: str,
        strategy: Literal["covered_call", "cash_secured_put"] | None = None,
        min_dte: int = 21,
        max_dte: int = 45,
        available_cash: float | None = None,
    ) -> dict:
        """Return normalized options chain data and, when requested, ranked covered-call or cash-secured-put candidates."""
        normalized_ticker = _normalize_ticker(ticker)
        if normalized_ticker is None:
            raise ValueError("ticker is required")
        started_at = perf_counter()
        cache_key = f"{normalized_ticker}|{strategy or 'chain'}|{min_dte}|{max_dte}|{available_cash or 'na'}"
        tool_args = {
            "ticker": normalized_ticker,
            "strategy": strategy,
            "min_dte": min_dte,
            "max_dte": max_dte,
            "available_cash": available_cash,
        }

        ctx.deps.tool_audit.mark_tool_used("fetch_options_chain_data")
        def _execute() -> dict:
            cached = ctx.deps.tool_audit.options_cache.get(cache_key)
            if cached is not None:
                _record_tool_execution(
                    ctx.deps,
                    tool_name="fetch_options_chain_data",
                    tool_args=tool_args,
                    result=cached.model_dump(),
                    cached=True,
                    started_at=started_at,
                )
                return cached.model_dump()
            try:
                option_type = "call" if strategy == "covered_call" else "put" if strategy == "cash_secured_put" else None
                chain = fetch_options_chain(
                    normalized_ticker,
                    option_type=option_type,
                    min_dte=min_dte,
                    max_dte=max_dte,
                )
                if strategy == "covered_call":
                    portfolio = _portfolio_snapshot(ctx.deps.user_id, normalized_ticker)
                    chain = rank_strategy_candidates(
                        chain,
                        strategy=strategy,
                        share_count=portfolio["ticker_shares"],
                    )
                elif strategy == "cash_secured_put":
                    chain = rank_strategy_candidates(
                        chain,
                        strategy=strategy,
                        cash_available=available_cash,
                    )

                for contract in chain.contracts:
                    ctx.deps.tool_audit.register_citation(
                        CitationOut(
                            id=f"option:{contract.option_symbol}",
                            kind="option",
                            label=(
                                f"{normalized_ticker} {contract.option_type.upper()} "
                                f"{contract.expiration_date} {contract.strike_price:.2f}"
                            ),
                            source=chain.data_source,
                            published_at=contract.quote_timestamp,
                            excerpt=(
                                f"Mid {contract.mid_price if contract.mid_price is not None else 'n/a'}, "
                                f"delta {contract.delta if contract.delta is not None else 'n/a'}, "
                                f"IV {contract.implied_volatility if contract.implied_volatility is not None else 'n/a'}"
                            ),
                        )
                    )

                ctx.deps.tool_audit.options_cache[cache_key] = chain
                result_payload = chain.model_dump()
                _record_tool_execution(
                    ctx.deps,
                    tool_name="fetch_options_chain_data",
                    tool_args=tool_args,
                    result=result_payload,
                    cached=False,
                    started_at=started_at,
                )
                return result_payload
            except Exception as exc:
                _record_tool_execution(
                    ctx.deps,
                    tool_name="fetch_options_chain_data",
                    tool_args=tool_args,
                    cached=False,
                    started_at=started_at,
                    error=str(exc),
                )
                raise
        return run_in_span("fetch_options_chain_data", _execute, span_type="tool", metadata=tool_args)

    return agent


def _run_groq_reasoner(user_prompt: str, deps: AgentDeps) -> AgentChatStructuredOut:
    agent = _get_groq_agent()
    base_prompt = _build_user_prompt(user_prompt, deps.history)

    def _execute() -> AgentChatStructuredOut:
        deps.tool_audit.agent_run_id = set_trace_identity(
            user_id=deps.user_id,
            session_id=deps.session_id,
            metadata={
                "prompt_version": PROMPT_VERSION,
                "model_id": settings.groq_model,
                "reasoning_source": "groq_gpt_oss_120b",
                "history": _format_history(deps.history) if capture_content_enabled() else None,
                "user_prompt": user_prompt if capture_content_enabled() else None,
            },
        ) or deps.tool_audit.agent_run_id

        def run_once(prompt: str):
            return agent.run_sync(
                user_prompt=prompt,
                deps=deps,
                model_settings=ModelSettings(
                    extra_body={
                        "reasoning_effort": settings.groq_reasoning_effort,
                    }
                ),
                metadata={
                    "user_id": deps.user_id,
                    "session_id": deps.session_id,
                    "prompt_version": PROMPT_VERSION,
                    "model_id": settings.groq_model,
                },
                event_stream_handler=_log_agent_events,
            )

        try:
            result = run_once(base_prompt)
        except Exception as exc:
            if not _looks_like_structured_output_error(exc):
                raise
            if observability_active():
                record_event(
                    "agent.run.structured_output_retry",
                    user_id=deps.user_id,
                    session_id=deps.session_id,
                    error=str(exc),
                )
            result = run_once(base_prompt + STRUCTURED_OUTPUT_REPAIR_NOTICE)

        deps.tool_audit.agent_run_id = getattr(result, "run_id", None) or current_trace_id() or deps.tool_audit.agent_run_id
        deps.tool_audit.final_reply = result.output.reply
        deps.tool_audit.final_citation_ids = list(result.output.citation_ids)
        if observability_active():
            record_event(
                "agent.run.completed",
                agent_run_id=deps.tool_audit.agent_run_id,
                user_id=deps.user_id,
                session_id=deps.session_id,
                tools_used=deps.tool_audit.tools_used,
                model_tool_calls=deps.tool_audit.model_tool_calls,
                model_tool_results=deps.tool_audit.model_tool_results,
                tool_executions=deps.tool_audit.tool_executions,
                final_reply=deps.tool_audit.final_reply if capture_content_enabled() else None,
                final_citation_ids=deps.tool_audit.final_citation_ids,
            )
            flush_traces()
        return result.output

    return run_in_span(
        "wealthai_agent_run",
        _execute,
        span_type="function",
        metadata={
            "user_id": deps.user_id,
            "session_id": deps.session_id,
            "model_id": settings.groq_model,
            "prompt_version": PROMPT_VERSION,
        },
    )


async def stream_agent_reasoning(
    *,
    user_id: str,
    user_prompt: str,
    session_id: str | None,
    history: list[ChatTurn],
) -> AsyncIterator[AgentStreamEvent]:
    deps = AgentDeps(user_id=user_id, session_id=session_id, history=history, tool_audit=ToolAudit())
    queue: asyncio.Queue[AgentStreamEvent | None] = asyncio.Queue()

    async def _emit(event: str, data: dict[str, Any]) -> None:
        await queue.put(AgentStreamEvent(event, data))

    async def _produce() -> None:
        latest_reply = ""

        async def _execute() -> None:
            nonlocal latest_reply
            deps.tool_audit.agent_run_id = set_trace_identity(
                user_id=deps.user_id,
                session_id=deps.session_id,
                metadata={
                    "prompt_version": PROMPT_VERSION,
                    "model_id": settings.groq_model,
                    "reasoning_source": "groq_gpt_oss_120b",
                    "history": _format_history(deps.history) if capture_content_enabled() else None,
                    "user_prompt": user_prompt if capture_content_enabled() else None,
                },
            ) or deps.tool_audit.agent_run_id

            await _emit("status", {"phase": "collecting_context", "label": "Gathering context"})

            if not settings.agent_use_groq:
                result = _run_fallback(user_prompt, deps, "agent_use_groq=false")
                await _emit("status", {"phase": "finalizing", "label": "Finalizing response"})
                await _emit("answer", {"content": result.reply})
                await _emit("final", _stream_final_payload(result))
                await _emit("done", {})
                return

            if not settings.groq_api_key:
                result = _run_fallback(user_prompt, deps, "missing_groq_api_key")
                await _emit("status", {"phase": "finalizing", "label": "Finalizing response"})
                await _emit("answer", {"content": result.reply})
                await _emit("final", _stream_final_payload(result))
                await _emit("done", {})
                return

            agent = _get_groq_agent()
            base_prompt = _build_user_prompt(user_prompt, deps.history)

            try:
                await _emit("status", {"phase": "reasoning", "label": "Reasoning"})
                async with agent.run_stream(
                    user_prompt=base_prompt,
                    output_type=str,
                    deps=deps,
                    instructions=(
                        "For this run, return plain markdown text only. "
                        "Do not emit JSON, tool-call wrapper prose, or structured output. "
                        "Citations will be attached separately after the response completes."
                    ),
                    model_settings=ModelSettings(
                        extra_body={
                            "reasoning_effort": settings.groq_reasoning_effort,
                        }
                    ),
                    metadata={
                        "user_id": deps.user_id,
                        "session_id": deps.session_id,
                        "prompt_version": PROMPT_VERSION,
                        "model_id": settings.groq_model,
                    },
                    event_stream_handler=_log_agent_events,
                ) as stream_result:
                    async for delta in stream_result.stream_text(delta=True, debounce_by=0.03):
                        if not delta:
                            continue
                        latest_reply += delta
                        await _emit("answer", {"content": latest_reply})

                    raw = await stream_result.get_output()

                deps.tool_audit.agent_run_id = (
                    _extract_run_id_from_messages(stream_result.all_messages())
                    or current_trace_id()
                    or deps.tool_audit.agent_run_id
                )
                deps.tool_audit.final_reply = raw
                deps.tool_audit.final_citation_ids = [citation.id for citation in _all_citations(deps.tool_audit)]
                if observability_active():
                    record_event(
                        "agent.run.completed",
                        agent_run_id=deps.tool_audit.agent_run_id,
                        user_id=deps.user_id,
                        session_id=deps.session_id,
                        tools_used=deps.tool_audit.tools_used,
                        model_tool_calls=deps.tool_audit.model_tool_calls,
                        model_tool_results=deps.tool_audit.model_tool_results,
                        tool_executions=deps.tool_audit.tool_executions,
                        final_reply=deps.tool_audit.final_reply if capture_content_enabled() else None,
                        final_citation_ids=deps.tool_audit.final_citation_ids,
                    )
                    flush_traces()

                result = AgentReasoningResult(
                    reply=raw,
                    citations=_all_citations(deps.tool_audit),
                    tools_used=list(deps.tool_audit.tools_used),
                    agent_run_id=deps.tool_audit.agent_run_id,
                    reasoning_source="groq_gpt_oss_120b",
                    model_id=settings.groq_model,
                    prompt_version=PROMPT_VERSION,
                    fallback_reason=None,
                )
            except Exception as exc:
                if observability_active():
                    record_event(
                        "agent.run.stream_error",
                        user_id=deps.user_id,
                        session_id=deps.session_id,
                        error=str(exc),
                    )
                    flush_traces()
                if isinstance(exc, ModelHTTPError):
                    result = _run_fallback(user_prompt, deps, f"groq_reasoner_http_error:{exc.status_code}:{exc.body}")
                else:
                    result = _run_fallback(user_prompt, deps, f"groq_reasoner_error:{type(exc).__name__}:{exc}")

            await _emit("status", {"phase": "finalizing", "label": "Finalizing response"})
            if result.reply != latest_reply:
                await _emit("answer", {"content": result.reply})
            await _emit("final", _stream_final_payload(result))
            await _emit("done", {})
            if observability_active():
                flush_traces()

        try:
            await run_in_span_async(
                "wealthai_agent_stream",
                _execute,
                span_type="function",
                metadata={
                    "user_id": deps.user_id,
                    "session_id": deps.session_id,
                    "model_id": settings.groq_model,
                    "prompt_version": PROMPT_VERSION,
                },
            )
        finally:
            await queue.put(None)

    producer = asyncio.create_task(_produce())
    try:
        while True:
            event = await queue.get()
            if event is None:
                break
            yield event
        await producer
    finally:
        if not producer.done():
            producer.cancel()


def _run_fallback(user_prompt: str, deps: AgentDeps, fallback_reason: str) -> AgentReasoningResult:
    return AgentReasoningResult(
        reply=_build_fallback_reply(user_prompt),
        citations=[],
        tools_used=[],
        agent_run_id=deps.tool_audit.agent_run_id or current_trace_id(),
        reasoning_source="fallback_deterministic",
        model_id=settings.groq_model,
        prompt_version=PROMPT_VERSION,
        fallback_reason=fallback_reason,
    )


def run_agent_reasoning(
    *,
    user_id: str,
    user_prompt: str,
    session_id: str | None,
    history: list[ChatTurn],
) -> AgentReasoningResult:
    deps = AgentDeps(
        user_id=user_id,
        session_id=session_id,
        history=history,
        tool_audit=ToolAudit(),
    )

    if not settings.agent_use_groq:
        return _run_fallback(user_prompt, deps, "agent_use_groq=false")

    if not settings.groq_api_key:
        return _run_fallback(user_prompt, deps, "missing_groq_api_key")

    try:
        raw = _run_groq_reasoner(user_prompt, deps)
        return _build_reasoning_result(raw, deps)
    except Exception as exc:
        if isinstance(exc, ModelHTTPError):
            return _run_fallback(user_prompt, deps, f"groq_reasoner_http_error:{exc.status_code}:{exc.body}")
        return _run_fallback(user_prompt, deps, f"groq_reasoner_error:{type(exc).__name__}:{exc}")
