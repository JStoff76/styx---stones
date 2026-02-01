"""
Base Strategy

Abstract base class for all trading strategies.
"""

from abc import ABC, abstractmethod
from typing import Dict, Optional
from dataclasses import dataclass
from enum import Enum


class SignalAction(Enum):
    """Trading signal action."""

    BUY = "buy"
    SELL = "sell"
    HOLD = "hold"


@dataclass
class Signal:
    """
    Trading signal with action and confidence.

    Attributes:
        action: BUY, SELL, or HOLD
        confidence: Signal strength from -1.0 (strong sell) to +1.0 (strong buy)
        reason: Optional explanation for the signal
        metadata: Additional strategy-specific data
    """

    action: SignalAction
    confidence: float  # -1.0 to +1.0
    reason: Optional[str] = None
    metadata: Optional[Dict] = None

    def __post_init__(self):
        """Validate signal parameters."""
        # Clamp confidence to valid range
        self.confidence = max(-1.0, min(1.0, self.confidence))

        # Ensure action matches confidence
        if self.confidence > 0 and self.action == SignalAction.SELL:
            self.action = SignalAction.BUY
        elif self.confidence < 0 and self.action == SignalAction.BUY:
            self.action = SignalAction.SELL
        elif abs(self.confidence) < 0.1:  # Very weak signal
            self.action = SignalAction.HOLD

    def __str__(self):
        return (
            f"Signal({self.action.value.upper()}, "
            f"confidence={self.confidence:.2f}"
            + (f", {self.reason}" if self.reason else "")
            + ")"
        )


class BaseStrategy(ABC):
    """
    Abstract base class for trading strategies.

    All strategies must implement the generate_signal() method.
    """

    def __init__(self, config: Dict):
        """
        Initialize strategy with configuration.

        Args:
            config: Strategy configuration dictionary
        """
        self.config = config
        self.name = self.__class__.__name__

    @abstractmethod
    def generate_signal(self, pair: str, market_data: Dict) -> Signal:
        """
        Generate a trading signal for a given pair.

        Args:
            pair: Trading pair (e.g., 'SHIBUSDT')
            market_data: Market data dictionary containing:
                - 'price': current price
                - 'prices': price history (pandas Series)
                - 'volumes': volume history (pandas Series)
                - 'ohlc': OHLC dataframe (optional)
                - any other relevant data

        Returns:
            Signal object with action and confidence
        """
        pass

    def __str__(self):
        return f"{self.name} Strategy"


# Usage example:
"""
from src.strategies.base_strategy import BaseStrategy, Signal, SignalAction

class SimpleMovingAverageStrategy(BaseStrategy):
    def __init__(self, config: Dict):
        super().__init__(config)
        self.short_period = config.get('short_period', 10)
        self.long_period = config.get('long_period', 50)

    def generate_signal(self, pair: str, market_data: Dict) -> Signal:
        prices = market_data.get('prices')

        if len(prices) < self.long_period:
            return Signal(SignalAction.HOLD, 0.0, "Insufficient data")

        # Calculate moving averages
        short_ma = prices.tail(self.short_period).mean()
        long_ma = prices.tail(self.long_period).mean()

        # Generate signal
        if short_ma > long_ma:
            confidence = min((short_ma - long_ma) / long_ma * 10, 1.0)
            return Signal(
                SignalAction.BUY,
                confidence,
                f"Short MA ({short_ma:.8f}) > Long MA ({long_ma:.8f})"
            )
        elif short_ma < long_ma:
            confidence = max((short_ma - long_ma) / long_ma * 10, -1.0)
            return Signal(
                SignalAction.SELL,
                confidence,
                f"Short MA ({short_ma:.8f}) < Long MA ({long_ma:.8f})"
            )
        else:
            return Signal(SignalAction.HOLD, 0.0, "MAs equal")

# Usage
strategy = SimpleMovingAverageStrategy({'short_period': 10, 'long_period': 50})
signal = strategy.generate_signal('SHIBUSDT', {
    'price': 0.000008,
    'prices': pd.Series([...])
})
print(signal)  # Signal(BUY, confidence=0.75, Short MA > Long MA)
"""
