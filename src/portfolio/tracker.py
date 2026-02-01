"""
Portfolio Tracker

Tracks portfolio state, open positions, and trade history.
"""

from typing import Dict, List, Optional
from dataclasses import dataclass
from datetime import datetime
from loguru import logger


@dataclass
class Trade:
    """Represents a completed trade."""

    trade_id: str
    pair: str
    side: str  # 'buy' or 'sell'
    amount: float
    price: float
    value: float
    timestamp: datetime
    pnl: Optional[float] = None


@dataclass
class Position:
    """Represents an open position."""

    pair: str
    side: str
    amount: float
    entry_price: float
    entry_time: datetime
    current_price: Optional[float] = None
    unrealized_pnl: Optional[float] = None

    def update_current_price(self, price: float):
        """Update current price and calculate unrealized P&L."""
        self.current_price = price

        if self.side == "buy":
            self.unrealized_pnl = (price - self.entry_price) * self.amount
        elif self.side == "sell":
            self.unrealized_pnl = (self.entry_price - price) * self.amount


class PortfolioTracker:
    """
    Tracks portfolio state and performance.

    Maintains:
    - Current balances
    - Open positions
    - Trade history
    - Portfolio value history
    - P&L tracking
    """

    def __init__(self, initial_balances: Dict[str, float]):
        """
        Initialize portfolio tracker.

        Args:
            initial_balances: Initial balances (e.g., {'USD': 10000})
        """
        self.initial_balances = initial_balances.copy()
        self.current_balances = initial_balances.copy()

        self.positions: Dict[str, Position] = {}
        self.trade_history: List[Trade] = []
        self.portfolio_value_history: List[Dict] = []

        self.total_trades = 0
        self.winning_trades = 0
        self.losing_trades = 0
        self.total_profit = 0.0
        self.total_loss = 0.0

        logger.info("Portfolio tracker initialized")
        logger.info(f"Initial balances: {self.initial_balances}")

    def update_balances(self, balances: Dict[str, float]):
        """
        Update current balances.

        Args:
            balances: New balance dictionary
        """
        self.current_balances = balances.copy()
        logger.debug(f"Balances updated: {self.current_balances}")

    def add_trade(self, trade: Trade):
        """
        Record a completed trade.

        Args:
            trade: Trade object to add
        """
        self.trade_history.append(trade)
        self.total_trades += 1

        # Track win/loss statistics
        if trade.pnl is not None:
            if trade.pnl > 0:
                self.winning_trades += 1
                self.total_profit += trade.pnl
            elif trade.pnl < 0:
                self.losing_trades += 1
                self.total_loss += abs(trade.pnl)

        logger.info(
            f"Trade recorded: {trade.side.upper()} {trade.amount} {trade.pair} "
            f"@ ${trade.price:.8f}"
            + (f" (P&L: ${trade.pnl:.2f})" if trade.pnl else "")
        )

    def update_position(
        self,
        pair: str,
        side: str,
        amount: float,
        entry_price: float,
        entry_time: Optional[datetime] = None,
    ):
        """
        Update or create a position.

        Args:
            pair: Trading pair
            side: 'buy' or 'sell'
            amount: Position amount
            entry_price: Entry price
            entry_time: Entry timestamp (defaults to now)
        """
        entry_time = entry_time or datetime.now()

        self.positions[pair] = Position(
            pair=pair,
            side=side,
            amount=amount,
            entry_price=entry_price,
            entry_time=entry_time,
        )

        logger.info(
            f"Position updated: {side.upper()} {amount} {pair} @ ${entry_price:.8f}"
        )

    def close_position(self, pair: str) -> Optional[Position]:
        """
        Close a position.

        Args:
            pair: Trading pair to close

        Returns:
            Closed position or None if not found
        """
        if pair not in self.positions:
            logger.warning(f"Cannot close position for {pair}: not found")
            return None

        position = self.positions.pop(pair)
        logger.info(f"Position closed: {pair}")

        return position

    def get_position(self, pair: str) -> Optional[Position]:
        """
        Get a specific position.

        Args:
            pair: Trading pair

        Returns:
            Position or None if not found
        """
        return self.positions.get(pair)

    def get_all_positions(self) -> Dict[str, Position]:
        """Get all open positions."""
        return self.positions.copy()

    def update_position_prices(self, prices: Dict[str, float]):
        """
        Update current prices for all positions and calculate unrealized P&L.

        Args:
            prices: Dictionary of pair -> current price
        """
        for pair, position in self.positions.items():
            if pair in prices:
                position.update_current_price(prices[pair])

    def get_total_value(self, prices: Dict[str, float]) -> float:
        """
        Calculate total portfolio value.

        Args:
            prices: Dictionary of asset -> price in USD

        Returns:
            Total portfolio value in USD
        """
        total = 0.0

        # Add cash balances
        for asset, balance in self.current_balances.items():
            if asset == "USD" or asset.endswith("USD"):
                total += balance
            elif asset in prices:
                total += balance * prices[asset]

        # Add unrealized P&L from positions
        for position in self.positions.values():
            if position.unrealized_pnl:
                total += position.unrealized_pnl

        return total

    def get_unrealized_pnl(self) -> float:
        """
        Get total unrealized P&L from open positions.

        Returns:
            Unrealized P&L
        """
        return sum(
            pos.unrealized_pnl for pos in self.positions.values() if pos.unrealized_pnl
        )

    def get_realized_pnl(self) -> float:
        """
        Get total realized P&L from closed trades.

        Returns:
            Realized P&L
        """
        return sum(trade.pnl for trade in self.trade_history if trade.pnl)

    def get_total_pnl(self, prices: Dict[str, float]) -> float:
        """
        Get total P&L (realized + unrealized).

        Args:
            prices: Current market prices

        Returns:
            Total P&L
        """
        # Update position prices
        self.update_position_prices(prices)

        # Calculate total value
        current_value = self.get_total_value(prices)
        initial_value = sum(self.initial_balances.values())

        return current_value - initial_value

    def record_portfolio_snapshot(self, prices: Dict[str, float]):
        """
        Record current portfolio state for historical tracking.

        Args:
            prices: Current market prices
        """
        snapshot = {
            "timestamp": datetime.now().isoformat(),
            "total_value": self.get_total_value(prices),
            "balances": self.current_balances.copy(),
            "positions": len(self.positions),
            "realized_pnl": self.get_realized_pnl(),
            "unrealized_pnl": self.get_unrealized_pnl(),
        }

        self.portfolio_value_history.append(snapshot)

    def get_trade_stats(self) -> Dict:
        """
        Get trading statistics.

        Returns:
            Dictionary of statistics
        """
        win_rate = (
            self.winning_trades / self.total_trades if self.total_trades > 0 else 0.0
        )

        avg_win = (
            self.total_profit / self.winning_trades if self.winning_trades > 0 else 0.0
        )

        avg_loss = (
            self.total_loss / self.losing_trades if self.losing_trades > 0 else 0.0
        )

        win_loss_ratio = avg_win / avg_loss if avg_loss > 0 else 0.0

        return {
            "total_trades": self.total_trades,
            "winning_trades": self.winning_trades,
            "losing_trades": self.losing_trades,
            "win_rate": win_rate,
            "avg_win": avg_win,
            "avg_loss": avg_loss,
            "win_loss_ratio": win_loss_ratio,
            "total_profit": self.total_profit,
            "total_loss": self.total_loss,
            "net_profit": self.total_profit - self.total_loss,
        }

    def get_summary(self, prices: Dict[str, float]) -> Dict:
        """
        Get portfolio summary.

        Args:
            prices: Current market prices

        Returns:
            Summary dictionary
        """
        total_value = self.get_total_value(prices)
        initial_value = sum(self.initial_balances.values())
        total_pnl = total_value - initial_value
        total_return_pct = (total_pnl / initial_value * 100) if initial_value > 0 else 0

        stats = self.get_trade_stats()

        return {
            "initial_value": initial_value,
            "current_value": total_value,
            "total_pnl": total_pnl,
            "total_return_pct": total_return_pct,
            "realized_pnl": self.get_realized_pnl(),
            "unrealized_pnl": self.get_unrealized_pnl(),
            "open_positions": len(self.positions),
            "total_trades": self.total_trades,
            "win_rate": stats["win_rate"],
            "win_loss_ratio": stats["win_loss_ratio"],
        }

    def reset(self):
        """Reset portfolio tracker to initial state."""
        self.current_balances = self.initial_balances.copy()
        self.positions.clear()
        self.trade_history.clear()
        self.portfolio_value_history.clear()

        self.total_trades = 0
        self.winning_trades = 0
        self.losing_trades = 0
        self.total_profit = 0.0
        self.total_loss = 0.0

        logger.info("Portfolio tracker reset to initial state")


# Usage example:
"""
from src.portfolio.tracker import PortfolioTracker, Trade
from datetime import datetime

# Initialize tracker
tracker = PortfolioTracker({'USD': 10000})

# Record a trade
trade = Trade(
    trade_id='123',
    pair='SHIBUSDT',
    side='buy',
    amount=1000000,
    price=0.000008,
    value=8.0,
    timestamp=datetime.now(),
    pnl=None  # Buy trade, no P&L yet
)
tracker.add_trade(trade)

# Update position
tracker.update_position(
    pair='SHIBUSDT',
    side='buy',
    amount=1000000,
    entry_price=0.000008
)

# Update prices and check P&L
prices = {'SHIB': 0.00001}
tracker.update_position_prices(prices)

pnl = tracker.get_total_pnl(prices)
print(f"Total P&L: ${pnl:.2f}")

# Get summary
summary = tracker.get_summary(prices)
print(summary)
"""
