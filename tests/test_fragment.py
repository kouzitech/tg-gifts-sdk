"""Tests for tg_gifts_sdk Fragment client."""

from __future__ import annotations

import pytest

from tg_gifts_sdk.auth import FragmentAuth
from tg_gifts_sdk.config import ClientConfig
from tg_gifts_sdk.fragment import FragmentClient, FragmentAPIError, FragmentRateLimitError
from tg_gifts_sdk.models import Venue


@pytest.fixture
def mock_auth() -> FragmentAuth:
    """Create mock auth."""
    return FragmentAuth(hash="abc123hash")


@pytest.fixture
def mock_config() -> ClientConfig:
    """Create mock config."""
    return ClientConfig()


@pytest.fixture
async def client(mock_auth: FragmentAuth) -> FragmentClient:
    """Create async client fixture."""
    async with FragmentClient(auth=mock_auth) as c:
        yield c


class TestFragmentClient:
    """Tests for FragmentClient."""

    def test_client_creation(self, mock_auth: FragmentAuth) -> None:
        """Test client creation."""
        client = FragmentClient(auth=mock_auth)
        assert client.auth == mock_auth
        assert client.config is not None

    def test_client_without_auth(self) -> None:
        """Test client creation without auth."""
        client = FragmentClient()
        assert client.auth is None

    @pytest.mark.asyncio
    async def test_context_manager(self, mock_auth: FragmentAuth) -> None:
        """Test async context manager."""
        async with FragmentClient(auth=mock_auth) as client:
            assert client._client is not None

    def test_get_headers(self, mock_auth: FragmentAuth) -> None:
        """Test header generation."""
        client = FragmentClient(auth=mock_auth)
        headers = client._get_headers()
        assert "authority" in headers
        assert headers["origin"] == "https://fragment.com"

    def test_get_hash(self, mock_auth: FragmentAuth) -> None:
        """Test hash retrieval."""
        client = FragmentClient(auth=mock_auth)
        assert client._get_hash() == "abc123hash"

    def test_normalize_gift_name(self, mock_auth: FragmentAuth) -> None:
        """Test gift name normalization."""
        client = FragmentClient(auth=mock_auth)
        assert client._normalize_gift_name("PlushPepe") == "Plush Pepe"
        assert client._normalize_gift_name("ToyBear") == "Toy Bear"
        assert client._normalize_gift_name("IceCream") == "Ice Cream"

    def test_parse_listing(self, mock_auth: FragmentAuth) -> None:
        """Test listing parsing."""
        client = FragmentClient(auth=mock_auth)

        data = {
            "id": "PlushPepe-123",
            "name": "PlushPepe",
            "model": "Wizard",
            "price": 100_500_000_000,  # nanoTON
            "owner": "user123",
        }

        listing = client._parse_listing(data)

        assert listing.gift_id == "PlushPepe-123"
        assert listing.gift_num == 123
        assert listing.gift_name == "Plush Pepe"
        assert listing.venue == Venue.FRAGMENT

    def test_parse_gift(self, mock_auth: FragmentAuth) -> None:
        """Test gift parsing."""
        client = FragmentClient(auth=mock_auth)

        data = {
            "id": "PlushPepe-456",
            "name": "PlushPepe",
            "model": "Wizard",
            "price": 50.0,
            "owner": "user123",
        }

        gift = client._parse_gift(data, "Plush Pepe", 456)

        assert gift.gift_id == "PlushPepe-456"
        assert gift.name == "Plush Pepe"
        assert gift.price == 50.0
        assert gift.venue == Venue.FRAGMENT


class TestFragmentAuth:
    """Tests for FragmentAuth."""

    def test_get_headers(self) -> None:
        """Test header generation."""
        auth = FragmentAuth(hash="abc123")
        headers = auth.get_headers()
        assert "authority" in headers
        assert headers["origin"] == "https://fragment.com"

    def test_get_hash(self) -> None:
        """Test hash retrieval."""
        auth = FragmentAuth(hash="test_hash")
        assert auth.get_hash() == "test_hash"

    def test_get_hash_empty(self) -> None:
        """Test hash with empty auth."""
        auth = FragmentAuth()
        assert auth.get_hash() == ""


class TestFragmentErrors:
    """Tests for Fragment error classes."""

    def test_api_error(self) -> None:
        """Test FragmentAPIError."""
        error = FragmentAPIError("Test error", status_code=500)
        assert str(error) == "Test error"
        assert error.status_code == 500

    def test_rate_limit_error(self) -> None:
        """Test FragmentRateLimitError."""
        error = FragmentRateLimitError("Rate limited", status_code=429)
        assert "Rate limited" in str(error)
        assert error.status_code == 429
        assert isinstance(error, FragmentAPIError)
