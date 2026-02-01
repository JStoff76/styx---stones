"""
Risk Manager

Enforces all risk controls including position sizing, stop-loss, take-profit,
daily loss limits, and emergency stops.

This is the MOST CRITICAL component for protecting capital.
"""

from typing import Dict, Optional
from dataclasses import dataclass
from datetime import datetime, timedelta
from loguru import logger


@dataclass
class Order:
    """Represents a trading order."""

    pair: str
    side: str  # 'buy' or 'sell'
    amount: float
    price: Optional[float] = None
    order_type: str = "limit"  # 'market' or 'limit'
    value: Optional[float] = None  # USD value of the order

    def __post_init__(self):
        """Calculate order value if not provided."""
        if self.value is None and self.price is not None:
            self.value = self.amount * self.price


@dataclass
class Position:
    """Represents an open trading position."""

    pair: str
    side: str
    amount: float
    entry_price: float
    entry_time: datetime
    stop_loss_price: Optional[float] = None
    take_profit_price: Optional[float] = None


class RiskManager:
    """
    Manages all risk controls and validates trades.

    This class is responsible for:
    - Position sizing
    - Stop-loss and take-profit triggers
    - Daily loss limits
    - Maximum drawdown protection
    - Emergency stop mechanism
    - Trade cooldown enforcement
    """

    def __init__(self, config: Dict):
        """
        Initialize risk manager with configuration.

        Args:
            config: Risk configuration dictionary from config.yaml
        """
        # Position sizing
        self.max_position_size_pct = config.get("max_position_size_pct", 2.0) / 100
        self.default_position_size_pct = config.get("default_position_size_pct", 1.0) / 100

        # Loss limits
        self.stop_loss_pct = config.get("stop_loss_pct", 3.0) / 100
        self.take_profit_pct = config.get("take_profit_pct", 10.0) / 100
        self.max_daily_loss_pct = config.get("max_daily_loss_pct", 10.0) / 100
        self.max_drawdown_pct = config.get("max_drawdown_pct", 20.0) / 100

        # Trading limits
        self.max_trades_per_day = config.get("max_trades_per_day", 20)
        self.cooldown_minutes = config.get("cooldown_minutes", 15)

        # Portfolio management
        self.min_reserve_balance = config.get("min_reserve_balance", 100)

        # State tracking
        self.daily_pnl = 0.0
        self.daily_trade_count = 0
        self.peak_portfolio_value = 0.0
        self.emergency_stop_triggered = False
        self.last_trade_time: Dict[str, datetime] = {}
        self.trade_start_date = datetime.now().date()

        logger.info("Risk manager initialized with configuration:")
        logger.info(f"  Max position size: {self.max_position_size_pct * 100:.1f}%")
        logger.info(f"  Stop loss: {self.stop_loss_pct * 100:.1f}%")
        logger.info(f"  Take profit: {self.take_profit_pct * 100:.1f}%")
        logger.info(f"  Max daily loss: {self.max_daily_loss_pct * 100:.1f}%")
        logger.info(f"  Max drawdown: {self.max_drawdown_pct * 100:.1f}%")
        logger.info(f"  Cooldown: {self.cooldown_minutes} minutes")

    def validate_trade(
        self, order: Order, portfolio_value: float, available_balance: float
    ) -> bool:
        """
        Validate if a trade is allowed based on all risk controls.

        Args:
            order: The order to validate
            portfolio_value: Current total portfolio value
            available_balance: Available cash balance

        Returns:
            True if trade is allowed, False otherwise
        """
        # Check emergency stop
        if self.emergency_stop_triggered:
            logger.critical("❌ TRADE REJECTED: Emergency stop is active")
            return False

        # Reset daily counters if new day
        self._reset_daily_counters_if_needed()

        # Check daily trade limit
        if self.daily_trade_count >= self.max_trades_per_day:
            logger.warning(
                f"❌ TRADE REJECTED: Daily trade limit reached ({self.max_trades_per_day})"
            )
            return False

        # Check cooldown period for this pair
        if not self._check_cooldown(order.pair):
            logger.warning(
                f"❌ TRADE REJECTED: Cooldown period active for {order.pair}"
            )
            return False

        # Check daily loss limit
        if not self._check_daily_loss_limit(portfolio_value):
            logger.critical(
                f"❌ TRADE REJECTED: Daily loss limit exceeded "
                f"({self.daily_pnl / portfolio_value * 100:.2f}%)"
            )
            self.emergency_stop_triggered = True
            return False

        # Check maximum drawdown
        if not self._check_max_drawdown(portfolio_value):
            logger.critical(
                f"❌ TRADE REJECTED: Maximum drawdown exceeded "
                f"({(self.peak_portfolio_value - portfolio_value) / self.peak_portfolio_value * 100:.2f}%)"
            )
            self.emergency_stop_triggered = True
            return False

        # Check position size
        if order.value and order.value > portfolio_value * self.max_position_size_pct:
            logger.warning(
                f"❌ TRADE REJECTED: Position size too large "
                f"(${order.value:.2f} > ${portfolio_value * self.max_position_size_pct:.2f})"
            )
            return False

        # Check sufficient balance
        if order.side == "buy" and order.value:
            required_balance = order.value + self.min_reserve_balance
            if available_balance < required_balance:
                logger.warning(
                    f"❌ TRADE REJECTED: Insufficient balance "
                    f"(${available_balance:.2f} < ${required_balance:.2f})"
                )
                return False

        # All checks passed
        logger.info(f"✅ Trade validation PASSED for {order.side} {order.pair}")
        return True

    def calculate_position_size(
        self, signal_confidence: float, portfolio_value: float
    ) -> float:
        """
        Calculate position size based on signal confidence and risk parameters.

        Uses a conservative approach: higher confidence = larger position (up to max).

        Args:
            signal_confidence: Signal confidence score (0.0 to 1.0)
            portfolio_value: Current total portfolio value

        Returns:
            Position size in USD
        """
        # Ensure confidence is in valid range
        confidence = max(0.0, min(1.0, abs(signal_confidence)))

        # Scale position size based on confidence
        # At 0.5 confidence: use default size
        # At 1.0 confidence: use max size
        if confidence >= 0.5:
            size_pct = self.default_position_size_pct + (
                confidence - 0.5
            ) * 2 * (self.max_position_size_pct - self.default_position_size_pct)
        else:
            # Below 0.5 confidence: scale down from default
            size_pct = confidence * 2 * self.default_position_size_pct

        position_size = portfolio_value * size_pct

        logger.debug(
            f"Position size calculated: ${position_size:.2f} "
            f"({size_pct * 100:.2f}% of portfolio) "
            f"for confidence {confidence:.2f}"
        )

        return position_size

    def should_stop_loss(
        self, position: Position, current_price: float
    ) -> bool:
        """
        Check if stop-loss should be triggered.

        Args:
            position: The position to check
            current_price: Current market price

        Returns:
            True if stop-loss should trigger
        """
        if position.side == "buy":
            # Long position: stop-loss triggers if price drops
            loss_pct = (current_price - position.entry_price) / position.entry_price

            if loss_pct <= -self.stop_loss_pct:
                logger.warning(
                    f"🛑 STOP-LOSS TRIGGERED for {position.pair}: "
                    f"{loss_pct * 100:.2f}% loss "
                    f"(entry: ${position.entry_price:.8f}, current: ${current_price:.8f})"
                )
                return True

        elif position.side == "sell":
            # Short position: stop-loss triggers if price rises
            loss_pct = (position.entry_price - current_price) / position.entry_price

            if loss_pct <= -self.stop_loss_pct:
                logger.warning(
                    f"🛑 STOP-LOSS TRIGGERED for {position.pair}: "
                    f"{loss_pct * 100:.2f}% loss "
                    f"(entry: ${position.entry_price:.8f}, current: ${current_price:.8f})"
                )
                return True

        return False

    def should_take_profit(
        self, position: Position, current_price: float
    ) -> bool:
        """
        Check if take-profit should be triggered.

        Args:
            position: The position to check
            current_price: Current market price

        Returns:
            True if take-profit should trigger
        """
        if position.side == "buy":
            # Long position: take profit if price rises
            gain_pct = (current_price - position.entry_price) / position.entry_price

            if gain_pct >= self.take_profit_pct:
                logger.info(
                    f"💰 TAKE-PROFIT TRIGGERED for {position.pair}: "
                    f"{gain_pct * 100:.2f}% gain "
                    f"(entry: ${position.entry_price:.8f}, current: ${current_price:.8f})"
                )
                return True

        elif position.side == "sell":
            # Short position: take profit if price drops
            gain_pct = (position.entry_price - current_price) / position.entry_price

            if gain_pct >= self.take_profit_pct:
                logger.info(
                    f"💰 TAKE-PROFIT TRIGGERED for {position.pair}: "
                    f"{gain_pct * 100:.2f}% gain "
                    f"(entry: ${position.entry_price:.8f}, current: ${current_price:.8f})"
                )
                return True

        return False

    def update_daily_pnl(self, pnl: float):
        """
        Update daily profit/loss tracking.

        Args:
            pnl: Profit/loss amount to add
        """
        self.daily_pnl += pnl
        logger.debug(f"Daily P&L updated: ${self.daily_pnl:.2f}")

    def update_peak_portfolio_value(self, portfolio_value: float):
        """
        Update peak portfolio value for drawdown calculation.

        Args:
            portfolio_value: Current portfolio value
        """
        if portfolio_value > self.peak_portfolio_value:
            self.peak_portfolio_value = portfolio_value
            logger.debug(f"New peak portfolio value: ${self.peak_portfolio_value:.2f}")

    def record_trade(self, pair: str):
        """
        Record a trade execution for cooldown and daily limit tracking.

        Args:
            pair: Trading pair that was traded
        """
        self.last_trade_time[pair] = datetime.now()
        self.daily_trade_count += 1
        logger.debug(
            f"Trade recorded for {pair}. Daily count: {self.daily_trade_count}/{self.max_trades_per_day}"
        )

    def reset_emergency_stop(self):
        """Reset emergency stop (use with caution)."""
        logger.warning("⚠️  Emergency stop has been RESET")
        self.emergency_stop_triggered = False

    # ========== PRIVATE HELPER METHODS ==========

    def _reset_daily_counters_if_needed(self):
        """Reset daily counters if a new day has started."""
        current_date = datetime.now().date()
        if current_date > self.trade_start_date:
            logger.info(f"New trading day: Resetting daily counters")
            self.daily_pnl = 0.0
            self.daily_trade_count = 0
            self.trade_start_date = current_date

    def _check_cooldown(self, pair: str) -> bool:
        """
        Check if cooldown period has passed for a trading pair.

        Args:
            pair: Trading pair to check

        Returns:
            True if cooldown has passed
        """
        if pair not in self.last_trade_time:
            return True

        time_since_last_trade = datetime.now() - self.last_trade_time[pair]
        cooldown_period = timedelta(minutes=self.cooldown_minutes)

        if time_since_last_trade < cooldown_period:
            remaining = (cooldown_period - time_since_last_trade).seconds // 60
            logger.debug(
                f"Cooldown active for {pair}: {remaining} minutes remaining"
            )
            return False

        return True

    def _check_daily_loss_limit(self, portfolio_value: float) -> bool:
        """
        Check if daily loss limit has been exceeded.

        Args:
            portfolio_value: Current portfolio value

        Returns:
            True if within limits
        """
        if portfolio_value == 0:
            return True

        loss_pct = self.daily_pnl / portfolio_value

        if loss_pct < -self.max_daily_loss_pct:
            logger.critical(
                f"Daily loss limit EXCEEDED: {loss_pct * 100:.2f}% "
                f"(limit: {self.max_daily_loss_pct * 100:.1f}%)"
            )
            return False

        return True

    def _check_max_drawdown(self, portfolio_value: float) -> bool:
        """
        Check if maximum drawdown has been exceeded.

        Args:
            portfolio_value: Current portfolio value

        Returns:
            True if within limits
        """
        if self.peak_portfolio_value == 0:
            return True

        current_drawdown = (
            self.peak_portfolio_value - portfolio_value
        ) / self.peak_portfolio_value

        if current_drawdown > self.max_drawdown_pct:
            logger.critical(
                f"Maximum drawdown EXCEEDED: {current_drawdown * 100:.2f}% "
                f"(limit: {self.max_drawdown_pct * 100:.1f}%)"
            )
            return False

        return True

    def get_status(self) -> Dict:
        """
        Get current risk manager status.

        Returns:
            Dictionary with current status
        """
        return {
            "emergency_stop": self.emergency_stop_triggered,
            "daily_pnl": self.daily_pnl,
            "daily_trade_count": self.daily_trade_count,
            "peak_portfolio_value": self.peak_portfolio_value,
            "max_trades_per_day": self.max_trades_per_day,
            "trade_date": self.trade_start_date.isoformat(),
        }


# Usage example:
"""
from src.risk.risk_manager import RiskManager, Order, Position
from src.utils.config_loader import get_full_config

config = get_full_config()
risk_manager = RiskManager(config['risk'])

# Validate a trade
order = Order(
    pair='SHIBUSDT',
    side='buy',
    amount=1000,
    price=0.000008,
    order_type='limit'
)

if risk_manager.validate_trade(order, portfolio_value=10000, available_balance=5000):
    print("Trade allowed!")
else:
    print("Trade rejected by risk manager")

# Check stop-loss
position = Position(
    pair='SHIBUSDT',
    side='buy',
    amount=1000,
    entry_price=0.000008,
    entry_time=datetime.now()
)

current_price = 0.0000075
if risk_manager.should_stop_loss(position, current_price):
    print("Stop-loss triggered!")
"""
