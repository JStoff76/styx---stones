"""
Paper Trading Engine

Simulates order execution without using real money.
Allows testing strategies risk-free before going live.
"""

from typing import Dict, List, Optional
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from loguru import logger
import uuid


class OrderStatus(Enum):
    """Order status enumeration."""

    PENDING = "pending"
    FILLED = "filled"
    CANCELLED = "cancelled"
    REJECTED = "rejected"


class OrderSide(Enum):
    """Order side enumeration."""

    BUY = "buy"
    SELL = "sell"


class OrderType(Enum):
    """Order type enumeration."""

    MARKET = "market"
    LIMIT = "limit"


@dataclass
class PaperOrder:
    """Represents a simulated order."""

    order_id: str
    pair: str
    side: OrderSide
    order_type: OrderType
    amount: float
    price: Optional[float] = None
    status: OrderStatus = OrderStatus.PENDING
    created_at: datetime = field(default_factory=datetime.now)
    filled_at: Optional[datetime] = None
    filled_price: Optional[float] = None
    filled_amount: Optional[float] = None


@dataclass
class PaperPosition:
    """Represents a simulated open position."""

    pair: str
    side: OrderSide
    amount: float
    entry_price: float
    entry_time: datetime
    order_id: str


class PaperTradingEngine:
    """
    Simulates order execution for paper trading.

    Tracks virtual balances, simulates fills at market prices,
    and maintains trade history.
    """

    def __init__(self, initial_balances: Dict[str, float]):
        """
        Initialize paper trading engine.

        Args:
            initial_balances: Initial virtual balances (e.g., {'USD': 10000, 'BTC': 0})
        """
        self.balances = initial_balances.copy()
        self.initial_balances = initial_balances.copy()

        self.open_orders: Dict[str, PaperOrder] = {}
        self.filled_orders: List[PaperOrder] = []
        self.cancelled_orders: List[PaperOrder] = []
        self.positions: Dict[str, PaperPosition] = {}

        logger.info("Paper trading engine initialized")
        logger.info(f"Initial balances: {self.initial_balances}")

    def place_order(
        self,
        pair: str,
        side: str,
        amount: float,
        order_type: str = "market",
        price: Optional[float] = None,
        current_market_price: Optional[float] = None,
    ) -> PaperOrder:
        """
        Place a simulated order.

        Args:
            pair: Trading pair (e.g., 'SHIBUSDT')
            side: 'buy' or 'sell'
            amount: Amount to trade
            order_type: 'market' or 'limit'
            price: Limit price (required for limit orders)
            current_market_price: Current market price for immediate fill simulation

        Returns:
            PaperOrder object
        """
        # Create order
        order = PaperOrder(
            order_id=str(uuid.uuid4()),
            pair=pair,
            side=OrderSide(side.lower()),
            order_type=OrderType(order_type.lower()),
            amount=amount,
            price=price,
        )

        logger.info(
            f"📝 Paper order placed: {order.side.value.upper()} {amount} {pair} "
            f"@ {order_type} {price if price else 'market'}"
        )

        # Add to open orders
        self.open_orders[order.order_id] = order

        # Simulate immediate fill for market orders
        if order_type == "market" and current_market_price:
            self._fill_order(order, current_market_price)

        return order

    def cancel_order(self, order_id: str) -> bool:
        """
        Cancel an open order.

        Args:
            order_id: ID of order to cancel

        Returns:
            True if cancelled successfully
        """
        if order_id not in self.open_orders:
            logger.warning(f"Cannot cancel order {order_id}: not found")
            return False

        order = self.open_orders.pop(order_id)
        order.status = OrderStatus.CANCELLED
        self.cancelled_orders.append(order)

        logger.info(f"❌ Order cancelled: {order_id}")
        return True

    def update_market_prices(self, prices: Dict[str, float]):
        """
        Update market prices and potentially fill limit orders.

        Args:
            prices: Dictionary of pair -> price
        """
        # Check if any limit orders should be filled
        for order_id, order in list(self.open_orders.items()):
            if order.order_type == OrderType.LIMIT and order.pair in prices:
                market_price = prices[order.pair]

                # Check if limit order should fill
                should_fill = False

                if order.side == OrderSide.BUY and order.price >= market_price:
                    # Buy limit fills when market price drops to or below limit price
                    should_fill = True
                elif order.side == OrderSide.SELL and order.price <= market_price:
                    # Sell limit fills when market price rises to or above limit price
                    should_fill = True

                if should_fill:
                    self._fill_order(order, order.price)

    def get_balance(self, asset: str = None) -> Dict[str, float]:
        """
        Get current balances.

        Args:
            asset: Specific asset to get balance for (optional)

        Returns:
            Balance(s)
        """
        if asset:
            return {asset: self.balances.get(asset, 0.0)}

        return self.balances.copy()

    def get_open_orders(self) -> List[PaperOrder]:
        """Get all open orders."""
        return list(self.open_orders.values())

    def get_filled_orders(self) -> List[PaperOrder]:
        """Get all filled orders."""
        return self.filled_orders.copy()

    def get_positions(self) -> Dict[str, PaperPosition]:
        """Get all open positions."""
        return self.positions.copy()

    def get_total_value(self, prices: Dict[str, float]) -> float:
        """
        Calculate total portfolio value in USD.

        Args:
            prices: Dictionary of asset -> price in USD

        Returns:
            Total portfolio value
        """
        total = 0.0

        for asset, balance in self.balances.items():
            if asset == "USD" or asset.endswith("USD"):
                total += balance
            elif asset in prices:
                total += balance * prices[asset]
            else:
                logger.warning(
                    f"No price available for {asset}, excluding from total value"
                )

        return total

    def get_pnl(self, prices: Dict[str, float]) -> float:
        """
        Calculate total profit/loss.

        Args:
            prices: Dictionary of asset -> price in USD

        Returns:
            Total P&L in USD
        """
        current_value = self.get_total_value(prices)
        initial_value = sum(self.initial_balances.values())

        return current_value - initial_value

    def get_trade_history(self) -> List[Dict]:
        """
        Get complete trade history.

        Returns:
            List of trade records
        """
        history = []

        for order in self.filled_orders:
            history.append(
                {
                    "order_id": order.order_id,
                    "pair": order.pair,
                    "side": order.side.value,
                    "amount": order.filled_amount,
                    "price": order.filled_price,
                    "value": order.filled_amount * order.filled_price,
                    "timestamp": order.filled_at.isoformat(),
                }
            )

        return history

    def reset(self):
        """Reset paper trading engine to initial state."""
        self.balances = self.initial_balances.copy()
        self.open_orders.clear()
        self.filled_orders.clear()
        self.cancelled_orders.clear()
        self.positions.clear()

        logger.info("Paper trading engine reset to initial state")

    # ========== PRIVATE METHODS ==========

    def _fill_order(self, order: PaperOrder, fill_price: float):
        """
        Simulate order fill.

        Args:
            order: Order to fill
            fill_price: Price at which to fill
        """
        # Extract base and quote currencies from pair
        # Example: SHIBUSDT -> base=SHIB, quote=USDT
        # For simplicity, we'll assume quote is always USD or USDT
        base_currency = order.pair.replace("USDT", "").replace("USD", "")
        quote_currency = "USD"  # Simplified

        # Check if we have sufficient balance
        if order.side == OrderSide.BUY:
            required_balance = order.amount * fill_price
            available_balance = self.balances.get(quote_currency, 0.0)

            if available_balance < required_balance:
                logger.error(
                    f"Insufficient balance for BUY: need ${required_balance:.2f}, "
                    f"have ${available_balance:.2f}"
                )
                order.status = OrderStatus.REJECTED
                return

            # Execute buy: subtract USD, add crypto
            self.balances[quote_currency] -= required_balance
            self.balances[base_currency] = (
                self.balances.get(base_currency, 0.0) + order.amount
            )

            logger.info(
                f"✅ FILLED BUY: {order.amount:.8f} {base_currency} @ ${fill_price:.8f} "
                f"(total: ${required_balance:.2f})"
            )

        elif order.side == OrderSide.SELL:
            available_balance = self.balances.get(base_currency, 0.0)

            if available_balance < order.amount:
                logger.error(
                    f"Insufficient {base_currency} for SELL: need {order.amount:.8f}, "
                    f"have {available_balance:.8f}"
                )
                order.status = OrderStatus.REJECTED
                return

            # Execute sell: subtract crypto, add USD
            received_usd = order.amount * fill_price
            self.balances[base_currency] -= order.amount
            self.balances[quote_currency] = (
                self.balances.get(quote_currency, 0.0) + received_usd
            )

            logger.info(
                f"✅ FILLED SELL: {order.amount:.8f} {base_currency} @ ${fill_price:.8f} "
                f"(received: ${received_usd:.2f})"
            )

        # Update order
        order.status = OrderStatus.FILLED
        order.filled_at = datetime.now()
        order.filled_price = fill_price
        order.filled_amount = order.amount

        # Move to filled orders
        if order.order_id in self.open_orders:
            del self.open_orders[order.order_id]
        self.filled_orders.append(order)

        # Update positions
        self._update_position(order, base_currency)

        logger.debug(f"Updated balances: {self.balances}")

    def _update_position(self, order: PaperOrder, base_currency: str):
        """
        Update position tracking after order fill.

        Args:
            order: Filled order
            base_currency: Base currency of the pair
        """
        if order.side == OrderSide.BUY:
            # Add or update position
            if base_currency in self.positions:
                # Average up position
                existing = self.positions[base_currency]
                total_amount = existing.amount + order.filled_amount
                avg_price = (
                    existing.entry_price * existing.amount
                    + order.filled_price * order.filled_amount
                ) / total_amount

                self.positions[base_currency] = PaperPosition(
                    pair=order.pair,
                    side=OrderSide.BUY,
                    amount=total_amount,
                    entry_price=avg_price,
                    entry_time=existing.entry_time,
                    order_id=order.order_id,
                )
            else:
                # New position
                self.positions[base_currency] = PaperPosition(
                    pair=order.pair,
                    side=OrderSide.BUY,
                    amount=order.filled_amount,
                    entry_price=order.filled_price,
                    entry_time=order.filled_at,
                    order_id=order.order_id,
                )

        elif order.side == OrderSide.SELL:
            # Reduce or close position
            if base_currency in self.positions:
                existing = self.positions[base_currency]
                new_amount = existing.amount - order.filled_amount

                if new_amount <= 0:
                    # Position closed
                    del self.positions[base_currency]
                else:
                    # Reduce position
                    self.positions[base_currency].amount = new_amount


# Usage example:
"""
from src.execution.paper_trading import PaperTradingEngine

# Initialize with $10,000
engine = PaperTradingEngine({'USD': 10000})

# Place a market buy order
order = engine.place_order(
    pair='SHIBUSDT',
    side='buy',
    amount=1000000,  # 1 million SHIB
    order_type='market',
    current_market_price=0.000008
)

# Check balance
balances = engine.get_balance()
print(f"Balances: {balances}")

# Place a limit sell order
order2 = engine.place_order(
    pair='SHIBUSDT',
    side='sell',
    amount=500000,
    order_type='limit',
    price=0.00001  # Sell at 0.00001
)

# Update with new market prices
engine.update_market_prices({'SHIBUSDT': 0.000011})

# Check P&L
pnl = engine.get_pnl({'SHIB': 0.000011})
print(f"P&L: ${pnl:.2f}")
"""
