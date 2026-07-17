from app.application.retry import retry


def test_retry_retries_transient_error(monkeypatch) -> None:
    attempts = []
    monkeypatch.setattr("app.application.retry.time.sleep", lambda _: None)

    @retry(attempts=3, base_delay=0.01, retry_on=(TimeoutError,))
    def flaky() -> str:
        attempts.append(1)
        if len(attempts) < 3:
            raise TimeoutError
        return "ok"

    assert flaky() == "ok"
    assert len(attempts) == 3
