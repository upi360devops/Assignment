from mock_repository.legacy_url_service import LegacyURLService


def test_create_and_resolve_short_url() -> None:
    service = LegacyURLService()

    service.create_short_url("abc123", "https://example.com")

    assert service.resolve_short_url("abc123") == "https://example.com"
