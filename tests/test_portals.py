"""Tests for tg_gifts_sdk Portals client."""

from __future__ import annotations

import pytest

from tg_gifts_sdk.auth import PortalsAuth
from tg_gifts_sdk.config import ClientConfig
from tg_gifts_sdk.models import Venue
from tg_gifts_sdk.portals import PortalsClient, PortalsAPIError, PortalsRateLimitError


@pytest.fixture
def mock_auth() -> PortalsAuth:
    """Create mock auth."""
    return PortalsAuth(init_data="user=123&auth=abc")


@pytest.fixture
def mock_config() -> ClientConfig:
    """Create mock config."""
    return ClientConfig()


@pytest.fixture
async def client(mock_auth: PortalsAuth) -> PortalsClient:
    """Create async client fixture."""
    async with PortalsClient(auth=mock_auth) as c:
        yield c


class TestPortalsClient:
    """Tests for PortalsClient."""

    def test_client_creation(self, mock_auth: PortalsAuth) -> None:
        """Test client creation."""
        client = PortalsClient(auth=mock_auth)
        assert client.auth == mock_auth
        assert client.config is not None

    def test_client_without_auth(self) -> None:
        """Test client creation without auth."""
        client = PortalsClient()
        assert client.auth is None

    @pytest.mark.asyncio
    async def test_context_manager(self, mock_auth: PortalsAuth) -> None:
        """Test async context manager."""
        async with PortalsClient(auth=mock_auth) as client:
            assert client._client is not None

    def test_get_headers(self, mock_auth: PortalsAuth) -> None:
        """Test header generation."""
        client = PortalsClient(auth=mock_auth)
        headers = client._get_headers()
        assert "authority" in headers
        assert headers["origin"] == "https://portals-market.com"

    def test_parse_listing(self, mock_auth: PortalsAuth) -> None:
        """Test listing parsing."""
        client = PortalsClient(auth=mock_auth)

        data = {
            "id": "gift_123",
            "number": 456,
            "name": "Plush Pepe",
            "model": "Wizard",
            "backdrop": "Onyx",
            "symbol": "Illuminati",
            "price": 100.5,
            "seller": "user123",
        }

        listing = client._parse_listing(data)

        assert listing.gift_id == "gift_123"
        assert listing.gift_num == 456
        assert listing.gift_name == "Plush Pepe"
        assert listing.price_ton == 100.5
        assert listing.venue == Venue.PORTALS
        assert len(listing.traits) == 3

    def test_parse_gift(self, mock_auth: PortalsAuth) -> None:
        """Test gift parsing."""
        client = PortalsClient(auth=mock_auth)

        data = {
            "id": "gift_123",
            "number": 456,
            "name": "Plush Pepe",
            "model": "Wizard",
            "price": 50.0,
            "status": "listed",
            "owner": "user123",
        }

        gift = client._parse_gift(data)

        assert gift.gift_id == "gift_123"
        assert gift.name == "Plush Pepe"
        assert gift.price == 50.0
        assert gift.venue == Venue.PORTALS


class TestPortalsAuth:
    """Tests for PortalsAuth."""

    def test_get_headers(self) -> None:
        """Test header generation."""
        auth = PortalsAuth(init_data="user=123&auth=abc")
        headers = auth.get_headers()
        assert "authority" in headers
        assert headers["origin"] == "https://portals-market.com"

    def test_get_user_id(self) -> None:
        """Test user ID extraction."""
        import urllib.parse

        user_data = {"id": 123456, "first_name": "Test"}
        user_json = urllib.parse.quote('{"id":123456,"first_name":"Test"}')
        init_data = f"user={user_json}&auth=abc"

        auth = PortalsAuth(init_data=init_data)
        assert auth.get_user_id() == 123456

    def test_get_user_id_empty(self) -> None:
        """Test user ID with empty init_data."""
        auth = PortalsAuth()
        assert auth.get_user_id() is None


class TestPortalsErrors:
    """Tests for Portals error classes."""

    def test_api_error(self) -> None:
        """Test PortalsAPIError."""
        error = PortalsAPIError("Test error", status_code=500)
        assert str(error) == "Test error"
        assert error.status_code == 500

    def test_rate_limit_error(self) -> None:
        """Test PortalsRateLimitError."""
        error = PortalsRateLimitError("Rate limited", status_code=429)
        assert "Rate limited" in str(error)
        assert error.status_code == 429
        assert isinstance(error, PortalsAPIError)
