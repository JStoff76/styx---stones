"""
Tests for Kraken API Client

Tests cover public/private API methods, error handling, and authentication.
"""

import pytest
from unittest.mock import Mock, patch, MagicMock
from src.api.kraken_client import KrakenClient, KrakenAPIError
import requests


@pytest.fixture
def kraken_client():
    """Create a Kraken client instance for testing."""
    return KrakenClient(api_key="test_key", api_secret="test_secret", tier="starter")


@pytest.fixture
def mock_response():
    """Create a mock response object."""
    mock = Mock()
    mock.status_code = 200
    mock.raise_for_status = Mock()
    return mock


class TestKrakenClientInitialization:
    """Test client initialization."""

    def test_init_with_credentials(self):
        """Test initialization with provided credentials."""
        client = KrakenClient(
            api_key="my_key", api_secret="my_secret", tier="intermediate"
        )

        assert client.api_key == "my_key"
        assert client.api_secret == "my_secret"
        assert client.tier == "intermediate"
        assert client.rate_limit == 2

    def test_init_default_tier(self):
        """Test initialization with default tier."""
        client = KrakenClient(api_key="key", api_secret="secret")

        assert client.tier == "starter"
        assert client.rate_limit == 1

    @patch.dict("os.environ", {"KRAKEN_API_KEY": "env_key", "KRAKEN_API_SECRET": "env_secret"})
    def test_init_from_environment(self):
        """Test initialization from environment variables."""
        client = KrakenClient()

        assert client.api_key == "env_key"
        assert client.api_secret == "env_secret"


class TestPublicAPIMethods:
    """Test public API methods."""

    @patch("src.api.kraken_client.requests.Session.get")
    def test_get_server_time(self, mock_get, kraken_client, mock_response):
        """Test get_server_time method."""
        mock_response.json.return_value = {
            "error": [],
            "result": {"unixtime": 1609459200, "rfc1123": "Fri, 01 Jan 21 00:00:00 +0000"},
        }
        mock_get.return_value = mock_response

        result = kraken_client.get_server_time()

        assert "unixtime" in result
        assert result["unixtime"] == 1609459200
        mock_get.assert_called_once()

    @patch("src.api.kraken_client.requests.Session.get")
    def test_get_ticker(self, mock_get, kraken_client, mock_response):
        """Test get_ticker method."""
        mock_response.json.return_value = {
            "error": [],
            "result": {
                "XXBTZUSD": {
                    "a": ["50000.00000", "1", "1.000"],
                    "b": ["49999.00000", "2", "2.000"],
                    "c": ["50000.10000", "0.00100000"],
                    "v": ["1000.12345678", "2000.23456789"],
                }
            },
        }
        mock_get.return_value = mock_response

        result = kraken_client.get_ticker("XXBTZUSD")

        assert "XXBTZUSD" in result
        assert "a" in result["XXBTZUSD"]  # Ask price
        mock_get.assert_called_once()

    @patch("src.api.kraken_client.requests.Session.get")
    def test_get_ticker_with_error(self, mock_get, kraken_client, mock_response):
        """Test get_ticker with API error."""
        mock_response.json.return_value = {
            "error": ["EQuery:Unknown asset pair"],
            "result": {},
        }
        mock_get.return_value = mock_response

        with pytest.raises(KrakenAPIError) as exc_info:
            kraken_client.get_ticker("INVALID")

        assert "EQuery:Unknown asset pair" in str(exc_info.value)

    @patch("src.api.kraken_client.requests.Session.get")
    def test_get_ohlc(self, mock_get, kraken_client, mock_response):
        """Test get_ohlc method."""
        mock_response.json.return_value = {
            "error": [],
            "result": {
                "XXBTZUSD": [
                    [1609459200, "50000.0", "50100.0", "49900.0", "50050.0", "50000.0", "10.5", 100]
                ],
                "last": 1609459200,
            },
        }
        mock_get.return_value = mock_response

        result = kraken_client.get_ohlc("XXBTZUSD", interval=1)

        assert "XXBTZUSD" in result
        assert "last" in result
        mock_get.assert_called_once()

    @patch("src.api.kraken_client.requests.Session.get")
    def test_get_order_book(self, mock_get, kraken_client, mock_response):
        """Test get_order_book method."""
        mock_response.json.return_value = {
            "error": [],
            "result": {
                "XXBTZUSD": {
                    "asks": [["50000.00000", "1.000", 1609459200]],
                    "bids": [["49999.00000", "2.000", 1609459200]],
                }
            },
        }
        mock_get.return_value = mock_response

        result = kraken_client.get_order_book("XXBTZUSD", count=10)

        assert "XXBTZUSD" in result
        assert "asks" in result["XXBTZUSD"]
        assert "bids" in result["XXBTZUSD"]

    @patch("src.api.kraken_client.requests.Session.get")
    def test_network_error(self, mock_get, kraken_client):
        """Test handling of network errors."""
        mock_get.side_effect = requests.exceptions.ConnectionError("Network error")

        with pytest.raises(KrakenAPIError) as exc_info:
            kraken_client.get_ticker("XXBTZUSD")

        assert "Request failed" in str(exc_info.value)


class TestPrivateAPIMethods:
    """Test private API methods."""

    @patch("src.api.kraken_client.requests.Session.post")
    def test_get_balance(self, mock_post, kraken_client, mock_response):
        """Test get_balance method."""
        mock_response.json.return_value = {
            "error": [],
            "result": {"ZUSD": "10000.0000", "XXBT": "0.5000"},
        }
        mock_post.return_value = mock_response

        result = kraken_client.get_balance()

        assert "ZUSD" in result
        assert result["ZUSD"] == 10000.0
        assert result["XXBT"] == 0.5
        mock_post.assert_called_once()

    @patch("src.api.kraken_client.requests.Session.post")
    def test_get_open_orders(self, mock_post, kraken_client, mock_response):
        """Test get_open_orders method."""
        mock_response.json.return_value = {
            "error": [],
            "result": {
                "open": {
                    "ORDER123": {
                        "status": "open",
                        "descr": {"pair": "XXBTZUSD", "type": "buy"},
                    }
                }
            },
        }
        mock_post.return_value = mock_response

        result = kraken_client.get_open_orders()

        assert "open" in result
        mock_post.assert_called_once()

    @patch("src.api.kraken_client.requests.Session.post")
    def test_place_order(self, mock_post, kraken_client, mock_response):
        """Test place_order method."""
        mock_response.json.return_value = {
            "error": [],
            "result": {"descr": {"order": "buy 1000 SHIBUSDT @ limit 0.000008"}, "txid": ["ORDER123"]},
        }
        mock_post.return_value = mock_response

        result = kraken_client.place_order(
            pair="SHIBUSDT", order_type="limit", side="buy", volume=1000, price=0.000008
        )

        assert "txid" in result
        assert result["txid"] == ["ORDER123"]
        mock_post.assert_called_once()

    def test_place_limit_order_without_price(self, kraken_client):
        """Test that limit orders require a price."""
        with pytest.raises(KrakenAPIError) as exc_info:
            kraken_client.place_order(pair="SHIBUSDT", order_type="limit", side="buy", volume=1000)

        assert "Price required for limit orders" in str(exc_info.value)

    @patch("src.api.kraken_client.requests.Session.post")
    def test_cancel_order(self, mock_post, kraken_client, mock_response):
        """Test cancel_order method."""
        mock_response.json.return_value = {"error": [], "result": {"count": 1}}
        mock_post.return_value = mock_response

        result = kraken_client.cancel_order("ORDER123")

        assert "count" in result
        assert result["count"] == 1
        mock_post.assert_called_once()

    @patch("src.api.kraken_client.requests.Session.post")
    def test_cancel_all_orders(self, mock_post, kraken_client, mock_response):
        """Test cancel_all_orders method."""
        mock_response.json.return_value = {"error": [], "result": {"count": 5}}
        mock_post.return_value = mock_response

        result = kraken_client.cancel_all_orders()

        assert "count" in result
        assert result["count"] == 5

    def test_private_method_without_credentials(self):
        """Test that private methods require credentials."""
        client = KrakenClient(api_key="", api_secret="")

        with pytest.raises(KrakenAPIError) as exc_info:
            client.get_balance()

        assert "API key and secret required" in str(exc_info.value)


class TestHelperMethods:
    """Test helper methods."""

    @patch("src.api.kraken_client.requests.Session.get")
    def test_connection_successful(self, mock_get, kraken_client, mock_response):
        """Test successful connection test."""
        mock_response.json.return_value = {
            "error": [],
            "result": {"unixtime": 1609459200},
        }
        mock_get.return_value = mock_response

        result = kraken_client.test_connection()

        assert result is True

    @patch("src.api.kraken_client.requests.Session.get")
    def test_connection_failed(self, mock_get, kraken_client):
        """Test failed connection test."""
        mock_get.side_effect = requests.exceptions.ConnectionError()

        result = kraken_client.test_connection()

        assert result is False

    @patch("src.api.kraken_client.requests.Session.post")
    def test_authentication_successful(self, mock_post, kraken_client, mock_response):
        """Test successful authentication test."""
        mock_response.json.return_value = {
            "error": [],
            "result": {"ZUSD": "10000.0"},
        }
        mock_post.return_value = mock_response

        result = kraken_client.test_authentication()

        assert result is True

    @patch("src.api.kraken_client.requests.Session.post")
    def test_authentication_failed(self, mock_post, kraken_client):
        """Test failed authentication test."""
        mock_post.side_effect = KrakenAPIError("Invalid API key")

        result = kraken_client.test_authentication()

        assert result is False


class TestSignatureGeneration:
    """Test signature generation for authenticated requests."""

    def test_signature_generation(self, kraken_client):
        """Test that signature is generated correctly."""
        urlpath = "/0/private/Balance"
        data = {"nonce": 1609459200000}
        secret = "test_secret_key_base64_encoded"

        # This just tests that the method runs without error
        # Actual signature validation would require matching Kraken's implementation
        signature = kraken_client._get_kraken_signature(urlpath, data, secret)

        assert isinstance(signature, str)
        assert len(signature) > 0
