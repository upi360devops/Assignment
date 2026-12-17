class LegacyURLService:
    def __init__(self) -> None:
        self.urls: dict[str, str] = {}

    def create_short_url(self, short_code: str, original_url: str) -> None:
        self.urls[short_code] = original_url

    def resolve_short_url(self, short_code: str) -> str | None:
        return self.urls.get(short_code)
