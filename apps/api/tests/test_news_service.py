from app.services import news


def test_build_exa_query_includes_subject_variants_and_question_terms(monkeypatch) -> None:
    monkeypatch.setattr(news, "_resolve_company_name", lambda _subject: "Meta Platforms")

    query = news._build_exa_query("META", "What is the latest sentiment after earnings guidance?")

    assert '"META"' in query
    assert '"Meta Platforms"' in query
    assert "sentiment" in query
    assert "earnings" in query


def test_search_news_evidence_ranks_relevant_excerpt_backed_results(monkeypatch) -> None:
    monkeypatch.setattr(news.settings, "exa_api_key", "exa-test")
    monkeypatch.setattr(news.settings, "news_return_limit", 2)
    monkeypatch.setattr(news.settings, "news_preferred_domains", "reuters.com,cnbc.com")
    monkeypatch.setattr(news, "_resolve_company_name", lambda _subject: "Meta Platforms")
    monkeypatch.setattr(
        news,
        "_exa_request",
        lambda _query, _question_context, _lookback_days: [
            {
                "title": "Meta rallies after upbeat ad outlook",
                "url": "https://www.reuters.com/world/us/meta-rallies-after-outlook-123",
                "publishedDate": "2026-03-27T09:00:00Z",
                "highlights": [
                    "Meta Platforms shares rose after management gave a stronger advertising outlook.",
                ],
                "score": 0.7,
            },
            {
                "title": "A local market wrap mentioning META in passing",
                "url": "https://example.com/market-wrap",
                "publishedDate": "2026-03-27T09:30:00Z",
                "highlights": [
                    "The broader market moved higher; META appeared only in a list of large-cap movers.",
                ],
                "score": 0.1,
            },
            {
                "title": "Meta launches enterprise AI ad tooling",
                "url": "https://www.cnbc.com/2026/03/27/meta-launches-ai-ad-tooling.html",
                "publishedDate": "2026-03-27T08:00:00Z",
                "text": "Meta Platforms unveiled new AI tools for advertisers and analysts said the move could support revenue momentum.",
                "score": 0.5,
            },
        ],
    )

    results = news.search_news_evidence("META", question_context="latest sentiment on Meta after outlook", lookback_days=7)

    assert len(results) == 2
    assert results[0].source == "reuters.com"
    assert results[0].excerpt is not None
    assert results[0].relevance_score is not None
    assert all(item.excerpt for item in results)
    assert all(item.url for item in results)


def test_search_news_evidence_falls_back_when_no_exa_key(monkeypatch) -> None:
    monkeypatch.setattr(news.settings, "exa_api_key", "")

    results = news.search_news_evidence("PLTR", question_context="latest sentiment")

    assert len(results) == 1
    assert results[0].source == "local-dev"
    assert results[0].excerpt is not None
