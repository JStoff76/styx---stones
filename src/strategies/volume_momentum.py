"""
Volume & Momentum Strategy

Analyzes trading volume and price momentum to generate signals.
High volume + positive momentum = strong buy signal for meme coins.
"""

from typing import Dict
import pandas as pd
import pandas_ta as ta
from loguru import logger

from src.strategies.base_strategy import BaseStrategy, Signal, SignalAction


class VolumeMomentumStrategy(BaseStrategy):
    """
    Volume and momentum-based trading strategy.

    Particularly effective for meme coins where volume spikes
    often precede large price movements.
    """

    def __init__(self, config: Dict):
        """
        Initialize volume/momentum strategy.

        Args:
            config: Configuration from strategies.yaml['volume_momentum']
        """
        super().__init__(config)

        # Volume configuration
        volume_config = config.get('volume', {})
        self.volume_spike_threshold = volume_config.get('spike_threshold', 2.0)
        self.volume_avg_period = volume_config.get('avg_period', 20)
        self.min_volume = volume_config.get('min_volume', 1000)

        # Momentum configuration
        momentum_config = config.get('momentum', {})
        self.momentum_period = momentum_config.get('period', 10)
        self.roc_period = momentum_config.get('roc_period', 12)
        self.combine_with_price = momentum_config.get('combine_with_price_action', True)

        # Signal rules
        signal_rules = config.get('signal_rules', {})
        self.require_both = signal_rules.get('require_both', True)
        self.confidence_multiplier = signal_rules.get('confidence_multiplier', 1.2)

        logger.info(
            f"Volume/Momentum strategy initialized: "
            f"volume_spike={self.volume_spike_threshold}x, momentum_period={self.momentum_period}"
        )

    def generate_signal(self, pair: str, market_data: Dict) -> Signal:
        """
        Generate signal based on volume and momentum.

        Args:
            pair: Trading pair
            market_data: Market data dictionary

        Returns:
            Signal with action and confidence
        """
        prices = market_data.get('prices')
        volumes = market_data.get('volumes')

        if prices is None or len(prices) < max(self.volume_avg_period, self.momentum_period) + 5:
            return Signal(
                SignalAction.HOLD,
                0.0,
                f"Insufficient data (need {max(self.volume_avg_period, self.momentum_period) + 5} periods)"
            )

        # Calculate volume signal
        volume_signal = self._calculate_volume_signal(volumes) if volumes is not None else None

        # Calculate momentum signal
        momentum_signal = self._calculate_momentum_signal(prices)

        # Combine signals
        return self._combine_signals(volume_signal, momentum_signal, pair)

    def _calculate_volume_signal(self, volumes: pd.Series) -> Dict:
        """
        Detect volume spikes.

        Args:
            volumes: Volume history

        Returns:
            Volume signal dictionary
        """
        try:
            if len(volumes) < self.volume_avg_period + 1:
                return {'detected': False, 'ratio': 0.0}

            # Calculate average volume
            avg_volume = volumes.iloc[:-1].tail(self.volume_avg_period).mean()
            current_volume = volumes.iloc[-1]

            # Check for volume spike
            if avg_volume > 0:
                volume_ratio = current_volume / avg_volume

                if volume_ratio >= self.volume_spike_threshold and current_volume >= self.min_volume:
                    confidence = min((volume_ratio - 1.0) / 2.0, 1.0)
                    return {
                        'detected': True,
                        'ratio': volume_ratio,
                        'confidence': confidence,
                        'reason': f'Volume spike: {volume_ratio:.1f}x average'
                    }

            return {'detected': False, 'ratio': current_volume / avg_volume if avg_volume > 0 else 0}

        except Exception as e:
            logger.error(f"Error calculating volume signal: {e}")
            return {'detected': False, 'ratio': 0.0}

    def _calculate_momentum_signal(self, prices: pd.Series) -> Dict:
        """
        Calculate price momentum.

        Args:
            prices: Price history

        Returns:
            Momentum signal dictionary
        """
        try:
            # Calculate Rate of Change (ROC)
            roc = ta.roc(prices, length=self.roc_period)

            if roc is None or len(roc) == 0:
                return {'action': 'hold', 'confidence': 0.0}

            current_roc = roc.iloc[-1]

            # Calculate momentum indicator
            momentum = ta.mom(prices, length=self.momentum_period)

            if momentum is None or len(momentum) == 0:
                current_momentum = 0
            else:
                current_momentum = momentum.iloc[-1]

            # Positive momentum = buy signal
            if current_roc > 0 and current_momentum > 0:
                confidence = min(abs(current_roc) / 10.0, 1.0)
                return {
                    'action': 'buy',
                    'confidence': confidence,
                    'roc': current_roc,
                    'momentum': current_momentum,
                    'reason': f'Positive momentum (ROC={current_roc:.2f}%)'
                }

            # Negative momentum = sell signal
            elif current_roc < 0 and current_momentum < 0:
                confidence = min(abs(current_roc) / 10.0, 1.0)
                return {
                    'action': 'sell',
                    'confidence': confidence,
                    'roc': current_roc,
                    'momentum': current_momentum,
                    'reason': f'Negative momentum (ROC={current_roc:.2f}%)'
                }

            else:
                return {
                    'action': 'hold',
                    'confidence': 0.0,
                    'roc': current_roc,
                    'momentum': current_momentum
                }

        except Exception as e:
            logger.error(f"Error calculating momentum signal: {e}")
            return {'action': 'hold', 'confidence': 0.0}

    def _combine_signals(self, volume_signal: Dict, momentum_signal: Dict, pair: str) -> Signal:
        """
        Combine volume and momentum signals.

        Args:
            volume_signal: Volume signal dictionary
            momentum_signal: Momentum signal dictionary
            pair: Trading pair

        Returns:
            Combined Signal
        """
        # If require_both, need both volume spike AND momentum
        if self.require_both:
            if volume_signal and volume_signal.get('detected') and momentum_signal['action'] != 'hold':
                action = SignalAction(momentum_signal['action'])

                # Boost confidence when both signals agree
                base_confidence = momentum_signal['confidence']
                volume_boost = volume_signal.get('confidence', 0.5)
                confidence = min(base_confidence * self.confidence_multiplier * (1 + volume_boost), 1.0)

                reason = f"{momentum_signal.get('reason', 'Momentum')} + {volume_signal.get('reason', 'Volume spike')}"

                metadata = {
                    'volume': volume_signal,
                    'momentum': momentum_signal,
                }

                logger.debug(f"{pair} Volume/Momentum: {action.value.upper()} (confidence={confidence:.2f})")

                return Signal(action, confidence, reason, metadata)

            else:
                return Signal(
                    SignalAction.HOLD,
                    0.0,
                    "No volume spike or weak momentum"
                )

        # If not requiring both, use momentum with volume boost
        else:
            if momentum_signal['action'] != 'hold':
                action = SignalAction(momentum_signal['action'])
                confidence = momentum_signal['confidence']

                # Boost confidence if volume spike detected
                if volume_signal and volume_signal.get('detected'):
                    confidence = min(confidence * self.confidence_multiplier, 1.0)
                    reason = f"{momentum_signal.get('reason')} with volume confirmation"
                else:
                    reason = momentum_signal.get('reason', 'Momentum signal')

                metadata = {
                    'volume': volume_signal,
                    'momentum': momentum_signal,
                }

                logger.debug(f"{pair} Volume/Momentum: {action.value.upper()} (confidence={confidence:.2f})")

                return Signal(action, confidence, reason, metadata)

            else:
                return Signal(
                    SignalAction.HOLD,
                    0.0,
                    "Weak or mixed signals"
                )


# Usage example:
"""
from src.strategies.volume_momentum import VolumeMomentumStrategy
from src.utils.config_loader import get_full_config
import pandas as pd

config = get_full_config()
strategy = VolumeMomentumStrategy(config['strategies']['volume_momentum'])

# Prepare market data
prices = pd.Series([...])  # Recent prices
volumes = pd.Series([...])  # Recent volumes

market_data = {
    'price': 0.000008,
    'prices': prices,
    'volumes': volumes,
}

signal = strategy.generate_signal('SHIBUSDT', market_data)
print(signal)  # Signal(BUY, confidence=0.85, Positive momentum + Volume spike)
"""
