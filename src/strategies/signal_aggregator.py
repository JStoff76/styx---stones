"""
Signal Aggregator

Combines signals from multiple strategies using weighted voting.
"""

from typing import Dict, List
from loguru import logger

from src.strategies.base_strategy import Signal, SignalAction


class SignalAggregator:
    """
    Aggregates signals from multiple trading strategies.

    Uses weighted voting to combine signals into a unified decision.
    """

    def __init__(self, strategies: Dict, weights: Dict, config: Dict):
        """
        Initialize signal aggregator.

        Args:
            strategies: Dictionary of strategy_name -> strategy_instance
            weights: Dictionary of strategy_name -> weight (must sum to 1.0)
            config: Aggregation configuration
        """
        self.strategies = strategies
        self.weights = weights

        # Validate weights
        weight_sum = sum(weights.values())
        if not (0.99 <= weight_sum <= 1.01):
            logger.warning(f"Strategy weights sum to {weight_sum}, normalizing to 1.0")
            total = sum(weights.values())
            self.weights = {k: v / total for k, v in weights.items()}

        # Configuration
        self.buy_threshold = config.get('buy_threshold', 0.7)
        self.sell_threshold = config.get('sell_threshold', -0.7)
        self.require_multiple = config.get('require_multiple_confirmations', True)
        self.min_confirmations = config.get('min_confirmations', 2)

        logger.info(f"Signal aggregator initialized with {len(strategies)} strategies")
        logger.info(f"Weights: {self.weights}")
        logger.info(f"Buy threshold: {self.buy_threshold}, Sell threshold: {self.sell_threshold}")

    def aggregate_signals(self, pair: str, market_data: Dict) -> Signal:
        """
        Generate aggregated signal from all strategies.

        Args:
            pair: Trading pair
            market_data: Market data dictionary

        Returns:
            Aggregated Signal
        """
        # Collect signals from all strategies
        signals = {}

        for strategy_name, strategy in self.strategies.items():
            try:
                signal = strategy.generate_signal(pair, market_data)
                signals[strategy_name] = signal
                logger.debug(
                    f"{strategy_name}: {signal.action.value.upper()} "
                    f"(confidence={signal.confidence:.2f})"
                )
            except Exception as e:
                logger.error(f"Error getting signal from {strategy_name}: {e}")
                signals[strategy_name] = Signal(SignalAction.HOLD, 0.0, f"Error: {e}")

        # Aggregate using weighted voting
        return self._weighted_aggregate(signals, pair)

    def _weighted_aggregate(self, signals: Dict[str, Signal], pair: str) -> Signal:
        """
        Aggregate signals using weighted voting.

        Args:
            signals: Dictionary of strategy_name -> Signal
            pair: Trading pair

        Returns:
            Aggregated Signal
        """
        # Calculate weighted confidence scores
        buy_score = 0.0
        sell_score = 0.0
        buy_count = 0
        sell_count = 0

        reasons = []

        for strategy_name, signal in signals.items():
            weight = self.weights.get(strategy_name, 0.0)

            if signal.action == SignalAction.BUY:
                buy_score += signal.confidence * weight
                buy_count += 1
                reasons.append(f"{strategy_name}:BUY({signal.confidence:.2f})")

            elif signal.action == SignalAction.SELL:
                sell_score += abs(signal.confidence) * weight
                sell_count += 1
                reasons.append(f"{strategy_name}:SELL({signal.confidence:.2f})")

        # Net score (positive = buy, negative = sell)
        net_score = buy_score - sell_score

        # Check if we have minimum confirmations
        if self.require_multiple:
            if buy_count < self.min_confirmations and sell_count < self.min_confirmations:
                return Signal(
                    SignalAction.HOLD,
                    0.0,
                    f"Insufficient confirmations (buy:{buy_count}, sell:{sell_count})",
                    metadata={'signals': signals, 'net_score': net_score}
                )

        # Determine action based on net score and thresholds
        if net_score >= self.buy_threshold:
            action = SignalAction.BUY
            confidence = min(net_score, 1.0)
            reason = f"Aggregated BUY signal (score={net_score:.2f})"

        elif net_score <= self.sell_threshold:
            action = SignalAction.SELL
            confidence = min(abs(net_score), 1.0)
            reason = f"Aggregated SELL signal (score={net_score:.2f})"

        else:
            action = SignalAction.HOLD
            confidence = 0.0
            reason = f"Weak signal (score={net_score:.2f}, threshold=±{self.buy_threshold})"

        logger.info(
            f"🎯 {pair} AGGREGATED: {action.value.upper()} "
            f"(confidence={confidence:.2f}, net_score={net_score:.2f}) - "
            f"buy_count={buy_count}, sell_count={sell_count}"
        )

        metadata = {
            'signals': {k: str(v) for k, v in signals.items()},
            'net_score': net_score,
            'buy_score': buy_score,
            'sell_score': sell_score,
            'buy_count': buy_count,
            'sell_count': sell_count,
            'reasons': reasons,
        }

        return Signal(action, confidence, reason, metadata)

    def get_strategy_summary(self, pair: str, market_data: Dict) -> Dict:
        """
        Get detailed summary of all strategy signals.

        Args:
            pair: Trading pair
            market_data: Market data dictionary

        Returns:
            Summary dictionary
        """
        signals = {}

        for strategy_name, strategy in self.strategies.items():
            try:
                signal = strategy.generate_signal(pair, market_data)
                signals[strategy_name] = {
                    'action': signal.action.value,
                    'confidence': signal.confidence,
                    'reason': signal.reason,
                    'weight': self.weights.get(strategy_name, 0.0),
                }
            except Exception as e:
                signals[strategy_name] = {
                    'action': 'error',
                    'confidence': 0.0,
                    'reason': str(e),
                    'weight': 0.0,
                }

        # Get aggregated signal
        aggregated = self.aggregate_signals(pair, market_data)

        return {
            'pair': pair,
            'individual_signals': signals,
            'aggregated': {
                'action': aggregated.action.value,
                'confidence': aggregated.confidence,
                'reason': aggregated.reason,
            },
        }


# Usage example:
"""
from src.strategies.signal_aggregator import SignalAggregator
from src.strategies.technical import TechnicalStrategy
from src.strategies.volume_momentum import VolumeMomentumStrategy
from src.utils.config_loader import get_full_config

# Load configuration
config = get_full_config()

# Initialize strategies
strategies = {
    'technical': TechnicalStrategy(config['strategies']['technical']),
    'volume_momentum': VolumeMomentumStrategy(config['strategies']['volume_momentum']),
}

# Initialize aggregator
aggregator = SignalAggregator(
    strategies=strategies,
    weights=config['strategy']['weights'],
    config=config['strategy']
)

# Get aggregated signal
market_data = {
    'price': 0.000008,
    'prices': pd.Series([...]),
    'volumes': pd.Series([...]),
}

signal = aggregator.aggregate_signals('SHIBUSDT', market_data)
print(signal)  # Signal(BUY, confidence=0.75, Aggregated BUY signal)

# Get detailed summary
summary = aggregator.get_strategy_summary('SHIBUSDT', market_data)
print(summary)
"""
