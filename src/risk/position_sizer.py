"""
Position Sizer

Calculates optimal position sizes using various sizing strategies.
"""

from typing import Dict, Optional
from loguru import logger
import math


class PositionSizer:
    """
    Calculates position sizes using different strategies.

    Strategies:
    - Fixed percentage: Always use X% of portfolio
    - Kelly Criterion: Optimal sizing based on win rate and win/loss ratio
    - Confidence-based: Scale position size with signal confidence
    """

    def __init__(self, config: Optional[Dict] = None):
        """
        Initialize position sizer.

        Args:
            config: Optional configuration dictionary
        """
        config = config or {}

        self.default_size_pct = config.get("default_position_size_pct", 1.0) / 100
        self.max_size_pct = config.get("max_position_size_pct", 2.0) / 100
        self.min_size_pct = config.get("min_position_size_pct", 0.5) / 100

        logger.info(f"Position sizer initialized:")
        logger.info(f"  Default size: {self.default_size_pct * 100:.2f}%")
        logger.info(f"  Max size: {self.max_size_pct * 100:.2f}%")
        logger.info(f"  Min size: {self.min_size_pct * 100:.2f}%")

    def fixed_percentage(
        self, portfolio_value: float, percentage: Optional[float] = None
    ) -> float:
        """
        Calculate position size using fixed percentage.

        Args:
            portfolio_value: Total portfolio value
            percentage: Percentage to use (defaults to default_size_pct)

        Returns:
            Position size in USD
        """
        pct = (percentage / 100) if percentage else self.default_size_pct
        pct = max(self.min_size_pct, min(self.max_size_pct, pct))

        position_size = portfolio_value * pct

        logger.debug(
            f"Fixed percentage sizing: ${position_size:.2f} ({pct * 100:.2f}%)"
        )

        return position_size

    def kelly_criterion(
        self,
        portfolio_value: float,
        win_rate: float,
        avg_win: float,
        avg_loss: float,
        fraction: float = 0.25,
    ) -> float:
        """
        Calculate position size using Kelly Criterion.

        Kelly % = (W - (1-W)/R) where:
        - W = win rate
        - R = avg_win / avg_loss

        We use a fractional Kelly (default 0.25) for safety.

        Args:
            portfolio_value: Total portfolio value
            win_rate: Historical win rate (0.0 to 1.0)
            avg_win: Average winning trade amount
            avg_loss: Average losing trade amount
            fraction: Kelly fraction to use (0.25 = quarter Kelly for safety)

        Returns:
            Position size in USD
        """
        if avg_loss == 0 or win_rate <= 0 or win_rate >= 1:
            logger.warning("Invalid Kelly parameters, using default sizing")
            return self.fixed_percentage(portfolio_value)

        # Calculate win/loss ratio
        win_loss_ratio = abs(avg_win / avg_loss)

        # Kelly formula
        kelly_pct = (win_rate - ((1 - win_rate) / win_loss_ratio))

        # Use fractional Kelly for safety
        kelly_pct = kelly_pct * fraction

        # Clamp to min/max
        kelly_pct = max(self.min_size_pct, min(self.max_size_pct, kelly_pct))

        position_size = portfolio_value * kelly_pct

        logger.debug(
            f"Kelly Criterion sizing: ${position_size:.2f} ({kelly_pct * 100:.2f}%) "
            f"[win_rate={win_rate:.2f}, R={win_loss_ratio:.2f}]"
        )

        return position_size

    def confidence_based(
        self, portfolio_value: float, confidence: float
    ) -> float:
        """
        Calculate position size based on signal confidence.

        Higher confidence = larger position (up to max).
        Lower confidence = smaller position (down to min).

        Args:
            portfolio_value: Total portfolio value
            confidence: Signal confidence (0.0 to 1.0)

        Returns:
            Position size in USD
        """
        # Clamp confidence to valid range
        confidence = max(0.0, min(1.0, abs(confidence)))

        # Scale linearly from min to max based on confidence
        if confidence >= 0.5:
            # Scale from default to max
            size_pct = self.default_size_pct + (confidence - 0.5) * 2 * (
                self.max_size_pct - self.default_size_pct
            )
        else:
            # Scale from min to default
            size_pct = self.min_size_pct + confidence * 2 * (
                self.default_size_pct - self.min_size_pct
            )

        position_size = portfolio_value * size_pct

        logger.debug(
            f"Confidence-based sizing: ${position_size:.2f} ({size_pct * 100:.2f}%) "
            f"for confidence {confidence:.2f}"
        )

        return position_size

    def volatility_adjusted(
        self,
        portfolio_value: float,
        current_volatility: float,
        normal_volatility: float = 0.02,
    ) -> float:
        """
        Adjust position size based on market volatility.

        Higher volatility = smaller position for risk management.
        Lower volatility = larger position.

        Args:
            portfolio_value: Total portfolio value
            current_volatility: Current market volatility (e.g., 0.05 = 5%)
            normal_volatility: Normal volatility level (default 2%)

        Returns:
            Position size in USD
        """
        # Calculate volatility ratio
        vol_ratio = normal_volatility / max(current_volatility, 0.001)

        # Scale position size inversely with volatility
        adjusted_pct = self.default_size_pct * vol_ratio

        # Clamp to min/max
        adjusted_pct = max(self.min_size_pct, min(self.max_size_pct, adjusted_pct))

        position_size = portfolio_value * adjusted_pct

        logger.debug(
            f"Volatility-adjusted sizing: ${position_size:.2f} ({adjusted_pct * 100:.2f}%) "
            f"[current_vol={current_volatility * 100:.2f}%, normal_vol={normal_volatility * 100:.2f}%]"
        )

        return position_size

    def calculate_shares(
        self, position_size_usd: float, current_price: float
    ) -> float:
        """
        Convert USD position size to number of shares/coins.

        Args:
            position_size_usd: Position size in USD
            current_price: Current price per unit

        Returns:
            Number of shares/coins to buy
        """
        if current_price <= 0:
            logger.error(f"Invalid price: {current_price}")
            return 0.0

        shares = position_size_usd / current_price

        logger.debug(
            f"Shares calculated: {shares:.8f} units @ ${current_price:.8f} = ${position_size_usd:.2f}"
        )

        return shares


# Usage example:
"""
from src.risk.position_sizer import PositionSizer

sizer = PositionSizer({
    'default_position_size_pct': 1.0,
    'max_position_size_pct': 2.0,
    'min_position_size_pct': 0.5
})

portfolio_value = 10000

# Fixed percentage
size1 = sizer.fixed_percentage(portfolio_value, percentage=1.5)

# Kelly Criterion
size2 = sizer.kelly_criterion(
    portfolio_value,
    win_rate=0.55,
    avg_win=100,
    avg_loss=50,
    fraction=0.25
)

# Confidence-based
size3 = sizer.confidence_based(portfolio_value, confidence=0.75)

# Volatility-adjusted
size4 = sizer.volatility_adjusted(
    portfolio_value,
    current_volatility=0.05,
    normal_volatility=0.02
)

# Convert to shares
current_price = 0.000008
shares = sizer.calculate_shares(size3, current_price)
"""
