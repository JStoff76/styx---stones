"""
Kraken API Client

Wrapper for Kraken REST API with rate limiting, authentication, and error handling.

API Documentation: https://docs.kraken.com/rest/
"""

import requests
import urllib.parse
import hashlib
import hmac
import base64
import time
from typing import Dict, List, Optional, Any
from ratelimit import limits, sleep_and_retry
import os
from loguru import logger


class KrakenAPIError(Exception):
    """Custom exception for Kraken API errors."""

    pass


class KrakenClient:
    """
    Client for interacting with Kraken REST API.

    Handles authentication, rate limiting, and error handling.
    """

    # API endpoints
    API_URL = "https://api.kraken.com"
    API_VERSION = "0"

    # Rate limits (calls per second) - adjust based on your Kraken tier
    # Starter: ~1 call/sec, Intermediate: ~2 calls/sec, Pro: ~3 calls/sec
    RATE_LIMITS = {
        "starter": 1,
        "intermediate": 2,
        "pro": 3,
    }

    def __init__(
        self,
        api_key: Optional[str] = None,
        api_secret: Optional[str] = None,
        tier: str = "starter",
    ):
        """
        Initialize Kraken API client.

        Args:
            api_key: Kraken API key (loaded from env if not provided)
            api_secret: Kraken API secret (loaded from env if not provided)
            tier: Account tier for rate limiting (starter, intermediate, pro)
        """
        self.api_key = api_key or os.getenv("KRAKEN_API_KEY", "")
        self.api_secret = api_secret or os.getenv("KRAKEN_API_SECRET", "")
        self.tier = tier

        # Set rate limit based on tier
        self.rate_limit = self.RATE_LIMITS.get(tier, 1)

        # Session for connection pooling
        self.session = requests.Session()
        self.session.headers.update({"User-Agent": "Styx-Stones-Trading-Bot/1.0"})

        logger.info(f"Kraken client initialized with tier: {tier}")

    def _get_kraken_signature(
        self, urlpath: str, data: Dict[str, Any], secret: str
    ) -> str:
        """
        Generate authentication signature for private API calls.

        Args:
            urlpath: API endpoint path
            data: POST data dictionary
            secret: API secret key

        Returns:
            Base64-encoded signature
        """
        # Get nonce
        postdata = urllib.parse.urlencode(data)

        # Create SHA256 hash
        encoded = (str(data["nonce"]) + postdata).encode()
        message = urlpath.encode() + hashlib.sha256(encoded).digest()

        # Create HMAC-SHA512 signature
        mac = hmac.new(base64.b64decode(secret), message, hashlib.sha512)
        sigdigest = base64.b64encode(mac.digest())

        return sigdigest.decode()

    @sleep_and_retry
    @limits(calls=1, period=1)  # Will be adjusted based on tier in _query methods
    def _query_public(
        self, endpoint: str, params: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        """
        Query public (unauthenticated) Kraken API endpoint.

        Args:
            endpoint: API endpoint name (e.g., 'Ticker', 'OHLC')
            params: Query parameters

        Returns:
            API response data

        Raises:
            KrakenAPIError: If API returns an error
        """
        url = f"{self.API_URL}/{self.API_VERSION}/public/{endpoint}"

        try:
            response = self.session.get(url, params=params, timeout=10)
            response.raise_for_status()

            data = response.json()

            # Check for Kraken API errors
            if data.get("error"):
                error_msg = ", ".join(data["error"])
                logger.error(f"Kraken API error: {error_msg}")
                raise KrakenAPIError(f"Kraken API error: {error_msg}")

            return data.get("result", {})

        except requests.exceptions.RequestException as e:
            logger.error(f"Request error querying {endpoint}: {e}")
            raise KrakenAPIError(f"Request failed: {e}")

    @sleep_and_retry
    @limits(calls=1, period=1)  # Will be adjusted based on tier
    def _query_private(
        self, endpoint: str, params: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        """
        Query private (authenticated) Kraken API endpoint.

        Args:
            endpoint: API endpoint name (e.g., 'Balance', 'AddOrder')
            params: POST parameters

        Returns:
            API response data

        Raises:
            KrakenAPIError: If API returns an error or auth fails
        """
        if not self.api_key or not self.api_secret:
            raise KrakenAPIError(
                "API key and secret required for private endpoints. "
                "Set KRAKEN_API_KEY and KRAKEN_API_SECRET environment variables."
            )

        url = f"{self.API_URL}/{self.API_VERSION}/private/{endpoint}"
        urlpath = f"/{self.API_VERSION}/private/{endpoint}"

        # Add nonce
        params = params or {}
        params["nonce"] = int(time.time() * 1000)

        # Generate signature
        signature = self._get_kraken_signature(urlpath, params, self.api_secret)

        # Set headers
        headers = {
            "API-Key": self.api_key,
            "API-Sign": signature,
        }

        try:
            response = self.session.post(url, data=params, headers=headers, timeout=10)
            response.raise_for_status()

            data = response.json()

            # Check for Kraken API errors
            if data.get("error"):
                error_msg = ", ".join(data["error"])
                logger.error(f"Kraken API error: {error_msg}")
                raise KrakenAPIError(f"Kraken API error: {error_msg}")

            return data.get("result", {})

        except requests.exceptions.RequestException as e:
            logger.error(f"Request error querying {endpoint}: {e}")
            raise KrakenAPIError(f"Request failed: {e}")

    # ========== PUBLIC API METHODS ==========

    def get_server_time(self) -> Dict[str, Any]:
        """
        Get Kraken server time.

        Returns:
            Server time info
        """
        return self._query_public("Time")

    def get_ticker(self, pair: str) -> Dict[str, Any]:
        """
        Get ticker information for a trading pair.

        Args:
            pair: Trading pair (e.g., 'XXBTZUSD', 'SHIBUSDT')

        Returns:
            Ticker data including prices, volume, etc.
        """
        logger.debug(f"Fetching ticker for {pair}")
        result = self._query_public("Ticker", {"pair": pair})
        return result

    def get_ohlc(
        self, pair: str, interval: int = 1, since: Optional[int] = None
    ) -> Dict[str, Any]:
        """
        Get OHLC (candlestick) data.

        Args:
            pair: Trading pair
            interval: Time interval in minutes (1, 5, 15, 30, 60, 240, 1440, 10080, 21600)
            since: Return data since this timestamp

        Returns:
            OHLC data and last timestamp
        """
        logger.debug(f"Fetching OHLC for {pair} (interval={interval})")

        params = {"pair": pair, "interval": interval}
        if since:
            params["since"] = since

        return self._query_public("OHLC", params)

    def get_order_book(self, pair: str, count: int = 10) -> Dict[str, Any]:
        """
        Get order book (market depth).

        Args:
            pair: Trading pair
            count: Number of asks/bids to retrieve (max 500)

        Returns:
            Order book with asks and bids
        """
        logger.debug(f"Fetching order book for {pair} (count={count})")
        return self._query_public("Depth", {"pair": pair, "count": count})

    def get_recent_trades(
        self, pair: str, since: Optional[int] = None
    ) -> Dict[str, Any]:
        """
        Get recent trades.

        Args:
            pair: Trading pair
            since: Return trades since this timestamp

        Returns:
            Recent trades and last timestamp
        """
        params = {"pair": pair}
        if since:
            params["since"] = since

        return self._query_public("Trades", params)

    # ========== PRIVATE API METHODS ==========

    def get_balance(self) -> Dict[str, float]:
        """
        Get account balance.

        Returns:
            Dictionary of asset balances
        """
        logger.debug("Fetching account balance")
        balance = self._query_private("Balance")

        # Convert string values to float
        return {asset: float(amount) for asset, amount in balance.items()}

    def get_open_orders(self) -> Dict[str, Any]:
        """
        Get open orders.

        Returns:
            Dictionary of open orders
        """
        logger.debug("Fetching open orders")
        return self._query_private("OpenOrders")

    def get_closed_orders(self, start: Optional[int] = None) -> Dict[str, Any]:
        """
        Get closed orders.

        Args:
            start: Starting timestamp

        Returns:
            Dictionary of closed orders
        """
        params = {}
        if start:
            params["start"] = start

        return self._query_private("ClosedOrders", params)

    def place_order(
        self,
        pair: str,
        order_type: str,
        side: str,
        volume: float,
        price: Optional[float] = None,
        validate: bool = False,
    ) -> Dict[str, Any]:
        """
        Place a new order.

        Args:
            pair: Trading pair (e.g., 'SHIBUSDT')
            order_type: Order type ('market' or 'limit')
            side: 'buy' or 'sell'
            volume: Order volume (amount to buy/sell)
            price: Limit price (required for limit orders)
            validate: If True, only validate order without placing it

        Returns:
            Order result with txid (transaction ID)

        Raises:
            KrakenAPIError: If order placement fails
        """
        logger.info(
            f"Placing {side} {order_type} order: {volume} {pair}"
            + (f" @ {price}" if price else "")
        )

        params = {
            "pair": pair,
            "type": side,
            "ordertype": order_type,
            "volume": str(volume),
        }

        if order_type == "limit":
            if price is None:
                raise KrakenAPIError("Price required for limit orders")
            params["price"] = str(price)

        if validate:
            params["validate"] = "true"

        result = self._query_private("AddOrder", params)

        if not validate:
            logger.info(f"Order placed successfully: {result.get('txid')}")

        return result

    def cancel_order(self, txid: str) -> Dict[str, Any]:
        """
        Cancel an open order.

        Args:
            txid: Transaction ID of the order to cancel

        Returns:
            Cancellation result
        """
        logger.info(f"Cancelling order: {txid}")

        result = self._query_private("CancelOrder", {"txid": txid})

        logger.info(f"Order cancelled: {txid}")
        return result

    def cancel_all_orders(self) -> Dict[str, Any]:
        """
        Cancel all open orders.

        Returns:
            Cancellation result
        """
        logger.warning("Cancelling ALL open orders")

        result = self._query_private("CancelAll")

        logger.info(f"All orders cancelled: {result.get('count', 0)} orders")
        return result

    # ========== HELPER METHODS ==========

    def test_connection(self) -> bool:
        """
        Test API connection by fetching server time.

        Returns:
            True if connection successful
        """
        try:
            server_time = self.get_server_time()
            logger.info(f"Connection test successful. Server time: {server_time}")
            return True
        except Exception as e:
            logger.error(f"Connection test failed: {e}")
            return False

    def test_authentication(self) -> bool:
        """
        Test API authentication by fetching account balance.

        Returns:
            True if authentication successful
        """
        try:
            balance = self.get_balance()
            logger.info("Authentication test successful")
            logger.debug(f"Account balance: {balance}")
            return True
        except Exception as e:
            logger.error(f"Authentication test failed: {e}")
            return False

    def close(self):
        """Close the session."""
        self.session.close()
        logger.info("Kraken client session closed")


# Usage example:
"""
from src.api.kraken_client import KrakenClient
from dotenv import load_dotenv

load_dotenv()

# Initialize client
client = KrakenClient(tier='starter')

# Test connection
if client.test_connection():
    print("Connected to Kraken!")

# Get ticker
ticker = client.get_ticker('XXBTZUSD')
print(f"BTC/USD Price: {ticker}")

# Get balance (requires API keys)
balance = client.get_balance()
print(f"Account balance: {balance}")

# Place order (validate only - doesn't actually place)
order = client.place_order(
    pair='SHIBUSDT',
    order_type='limit',
    side='buy',
    volume=1000,
    price=0.000008,
    validate=True  # Set to False for real order
)
print(f"Order validation: {order}")
"""
