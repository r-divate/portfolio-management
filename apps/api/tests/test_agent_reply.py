from app.agent import service


def test_trim_history_keeps_recent_messages_only() -> None:
    history = [service.ChatTurn(role="user", content=f"Message {index}") for index in range(20)]

    trimmed = service._trim_history(history)

    assert len(trimmed) == service.MAX_HISTORY_MESSAGES
    assert trimmed[0].content == "Message 8"
    assert trimmed[-1].content == "Message 19"
