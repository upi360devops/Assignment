from pathlib import Path

import run


def test_reload_watches_only_application_sources(monkeypatch) -> None:
    captured: dict[str, object] = {}

    def fake_run(application: str, **options: object) -> None:
        captured["application"] = application
        captured.update(options)

    monkeypatch.setattr(run.uvicorn, "run", fake_run)

    run.main(["--reload", "--port", "8001"])

    assert captured["application"] == "app.main:app"
    assert captured["reload"] is True
    assert captured["port"] == 8001
    assert captured["reload_dirs"] == [str(Path(run.APP_DIR))]


def test_default_launcher_does_not_enable_reload(monkeypatch) -> None:
    captured: dict[str, object] = {}
    monkeypatch.setattr(
        run.uvicorn,
        "run",
        lambda application, **options: captured.update({"application": application, **options}),
    )

    run.main([])

    assert captured["reload"] is False
    assert "reload_dirs" not in captured
