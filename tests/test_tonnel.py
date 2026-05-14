"""Tests for tg_gifts_sdk Tonnel client."""

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock, patch

import pytest
import httpx

from tg_gifts_sdk.auth import TonnelAuth
from tg_gifts_sdk.config import ClientConfig
from tg_gifts_sdk.models import Asset, SortOrder, Venue
from tg_gifts_sdk.tonnel import TonnelClient, TonnelAPIError, TonnelRateLimitError


@pytest.fixture
def mock_auth() -> TonnelAuth:
    """Create mock auth."""
    return TonnelAuth(init_data="user=123&auth=abc")


@pytest.fixture
def mock_config() -> ClientConfig:
    """Create mock config."""
    return ClientConfig(
        retry=pytest.importorskip("tenacity").RetryConfig(max_attempts=1),
    )


@pytest.fixture
async def client(mock_auth: TonnelAuth) -> TonnelClient:
    """Create async client fixture."""
    async with TonnelClient(auth=mock_auth) as c:
        yield c


class TestTonnelClient:
    """Tests for TonnelClient."""

    def test_client_creation(self, mock_auth: TonnelAuth) -> None:
        """Test client creation."""
        client = TonnelClient(auth=mock_auth)
        assert client.auth == mock_auth
        assert client.config is not None

    def test_client_without_auth(self) -> None:
        """Test client creation without auth."""
        client = TonnelClient()
        assert client.auth is None

    @pytest.mark.asyncio
    async def test_context_manager(self, mock_auth: TonnelAuth) -> None:
        """Test async context manager."""
        async with TonnelClient(auth=mock_auth) as client:
            assert client._client is not None

        # Client should be closed after exiting
        assert client._client is None or client._client.is_closed

    def test_get_headers(self, mock_auth: TonnelAuth) -> None:
        """Test header generation."""
        client = TonnelClient(auth=mock_auth)
        headers = client._get_headers()
        assert "authority" in headers
        assert headers["content-type"] == "application/json"

    def test_parse_listing(self, mock_auth: TonnelAuth) -> None:
        """Test listing parsing."""
        client = TonnelClient(auth=mock_auth)

        data = {
            "gift_id": 123,
            "gift_num": 456,
            "gift_name": "Plush Pepe",
            "model": "Wizard (1.5%)",
            "backdrop": "Onyx Black (2%)",
            "symbol": "Illuminati (0.5%)",
            "price": 100_000_000_000,  # 100 nanoTON -> 0.0001 TON
            "asset": "TON",
            "seller": "user123",
        }

        listing = client._parse_listing(data)

        assert listing.gift_id == "123"
        assert listing.gift_num == 456
        assert listing.gift_name == "Plush Pepe"
        assert listing.model == "Wizard"
        assert listing.backdrop == "Onyx Black"
        assert listing.symbol == "Illuminati"
        assert listing.venue == Venue.TONNEL
        assert len(listing.traits) == 3

    def test_parse_gift(self, mock_auth: TonnelAuth) -> None:
        """Test gift parsing."""
        client = TonnelClient(auth=mock_auth)

        data = {
            "gift_id": 123,
            "gift_num": 456,
            "name": "Plush Pepe",
            "model": "Wizard",
            "price": 50.0,
            "status": "listed",
            "export_at": "2024-01-01T00:00:00Z",
        }

        gift = client._parse_gift(data)

        assert gift.gift_id == "123"
        assert gift.name == "Plush Pepe"
        assert gift.price == 50.0


class TestTonnelAuth:
    """Tests for TonnelAuth."""

    def test_get_headers(self) -> None:
        """Test header generation."""
        auth = TonnelAuth(init_data="user=123&auth=abc")
        headers = auth.get_headers()
        assert "authority" in headers
        assert headers["origin"] == "https://market.tonnel.network"

    def test_get_user_id(self) -> None:
        """Test user ID extraction."""
        import urllib.parse

        user_data = {"id": 123456, "first_name": "Test"}
        user_json = urllib.parse.quote('{"id":123456,"first_name":"Test"}')
        init_data = f"user={user_json}&auth=abc"

        auth = TonnelAuth(init_data=init_data)
        assert auth.get_user_id() == 123456

    def test_get_user_id_empty(self) -> None:
        """Test user ID with empty init_data."""
        auth = TonnelAuth()
        assert auth.get_user_id() is None


class TestTonnelErrors:
    """Tests for Tonnel error classes."""

    def test_api_error(self) -> None:
        """Test TonnelAPIError."""
        error = TonnelAPIError("Test error", status_code=500)
        assert str(error) == "Test error"
        assert error.status_code == 500

    def test_rate_limit_error(self) -> None:
        """Test TonnelRateLimitError."""
        error = TonnelRateLimitError("Rate limited", status_code=429)
        assert "Rate limited" in str(error)
        assert error.status_code == 429
        assert isinstance(error, TonnelAPIError)
