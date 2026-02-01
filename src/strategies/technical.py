"""
Technical Analysis Strategy

Implements technical indicators: RSI, MACD, Moving Averages, Bollinger Bands.
"""

from typing import Dict
import pandas as pd
import pandas_ta as ta
from loguru import logger

from src.strategies.base_strategy import BaseStrategy, Signal, SignalAction


class TechnicalStrategy(BaseStrategy):
    """
    Technical analysis-based trading strategy.

    Uses multiple technical indicators:
    - RSI (Relative Strength Index): Overbought/oversold
    - MACD (Moving Average Convergence Divergence): Trend following
    - Moving Averages: Crossover signals
    - Bollinger Bands: Volatility breakouts
    """

    def __init__(self, config: Dict):
        """
        Initialize technical strategy.

        Args:
            config: Configuration from strategies.yaml['technical']
        """
        super().__init__(config)

        # RSI configuration
        rsi_config = config.get('indicators', {}).get('rsi', {})
        self.rsi_period = rsi_config.get('period', 14)
        self.rsi_overbought = rsi_config.get('overbought', 70)
        self.rsi_oversold = rsi_config.get('oversold', 30)

        # MACD configuration
        macd_config = config.get('indicators', {}).get('macd', {})
        self.macd_fast = macd_config.get('fast_period', 12)
        self.macd_slow = macd_config.get('slow_period', 26)
        self.macd_signal = macd_config.get('signal_period', 9)

        # Moving averages configuration
        ma_config = config.get('indicators', {}).get('moving_averages', {})
        self.ma_short = ma_config.get('short_period', 10)
        self.ma_long = ma_config.get('long_period', 50)
        self.ma_type = ma_config.get('ma_type', 'ema')

        # Bollinger Bands configuration
        bb_config = config.get('indicators', {}).get('bollinger_bands', {})
        self.bb_period = bb_config.get('period', 20)
        self.bb_std = bb_config.get('std_dev', 2)

        # Signal rules
        signal_rules = config.get('signal_rules', {})
        self.require_multiple = signal_rules.get('require_multiple_confirmations', True)
        self.min_confirmations = signal_rules.get('min_confirmations', 2)

        logger.info(f"Technical strategy initialized: RSI={self.rsi_period}, MACD=({self.macd_fast},{self.macd_slow},{self.macd_signal})")

    def generate_signal(self, pair: str, market_data: Dict) -> Signal:
        """
        Generate trading signal based on technical indicators.

        Args:
            pair: Trading pair
            market_data: Market data dictionary

        Returns:
            Signal with action and confidence
        """
        prices = market_data.get('prices')

        if prices is None or len(prices) < self.ma_long + 10:
            return Signal(
                SignalAction.HOLD,
                0.0,
                f"Insufficient data (need {self.ma_long + 10} periods)"
            )

        # Calculate all indicators
        signals = []

        # 1. RSI Signal
        rsi_signal = self._calculate_rsi_signal(prices)
        signals.append(rsi_signal)

        # 2. MACD Signal
        macd_signal = self._calculate_macd_signal(prices)
        signals.append(macd_signal)

        # 3. Moving Average Signal
        ma_signal = self._calculate_ma_signal(prices)
        signals.append(ma_signal)

        # 4. Bollinger Bands Signal
        bb_signal = self._calculate_bb_signal(prices)
        signals.append(bb_signal)

        # Aggregate signals
        return self._aggregate_signals(signals, pair)

    def _calculate_rsi_signal(self, prices: pd.Series) -> Dict:
        """Calculate RSI-based signal."""
        try:
            rsi = ta.rsi(prices, length=self.rsi_period)

            if rsi is None or len(rsi) == 0:
                return {'action': 'hold', 'confidence': 0.0, 'indicator': 'RSI', 'value': None}

            current_rsi = rsi.iloc[-1]

            # Oversold = Buy signal
            if current_rsi < self.rsi_oversold:
                confidence = (self.rsi_oversold - current_rsi) / self.rsi_oversold
                return {
                    'action': 'buy',
                    'confidence': min(confidence, 1.0),
                    'indicator': 'RSI',
                    'value': current_rsi,
                    'reason': f'RSI oversold ({current_rsi:.1f})'
                }

            # Overbought = Sell signal
            elif current_rsi > self.rsi_overbought:
                confidence = (current_rsi - self.rsi_overbought) / (100 - self.rsi_overbought)
                return {
                    'action': 'sell',
                    'confidence': min(confidence, 1.0),
                    'indicator': 'RSI',
                    'value': current_rsi,
                    'reason': f'RSI overbought ({current_rsi:.1f})'
                }

            else:
                return {'action': 'hold', 'confidence': 0.0, 'indicator': 'RSI', 'value': current_rsi}

        except Exception as e:
            logger.error(f"Error calculating RSI: {e}")
            return {'action': 'hold', 'confidence': 0.0, 'indicator': 'RSI', 'value': None}

    def _calculate_macd_signal(self, prices: pd.Series) -> Dict:
        """Calculate MACD-based signal."""
        try:
            macd_result = ta.macd(prices, fast=self.macd_fast, slow=self.macd_slow, signal=self.macd_signal)

            if macd_result is None or len(macd_result) < 2:
                return {'action': 'hold', 'confidence': 0.0, 'indicator': 'MACD', 'value': None}

            # MACD line and signal line
            macd_line = macd_result[f'MACD_{self.macd_fast}_{self.macd_slow}_{self.macd_signal}']
            signal_line = macd_result[f'MACDs_{self.macd_fast}_{self.macd_slow}_{self.macd_signal}']

            current_macd = macd_line.iloc[-1]
            current_signal = signal_line.iloc[-1]
            prev_macd = macd_line.iloc[-2]
            prev_signal = signal_line.iloc[-2]

            # Bullish crossover: MACD crosses above signal
            if prev_macd <= prev_signal and current_macd > current_signal:
                confidence = min(abs(current_macd - current_signal) / abs(current_signal) * 2, 1.0)
                return {
                    'action': 'buy',
                    'confidence': confidence,
                    'indicator': 'MACD',
                    'value': current_macd,
                    'reason': 'MACD bullish crossover'
                }

            # Bearish crossover: MACD crosses below signal
            elif prev_macd >= prev_signal and current_macd < current_signal:
                confidence = min(abs(current_macd - current_signal) / abs(current_signal) * 2, 1.0)
                return {
                    'action': 'sell',
                    'confidence': confidence,
                    'indicator': 'MACD',
                    'value': current_macd,
                    'reason': 'MACD bearish crossover'
                }

            else:
                return {'action': 'hold', 'confidence': 0.0, 'indicator': 'MACD', 'value': current_macd}

        except Exception as e:
            logger.error(f"Error calculating MACD: {e}")
            return {'action': 'hold', 'confidence': 0.0, 'indicator': 'MACD', 'value': None}

    def _calculate_ma_signal(self, prices: pd.Series) -> Dict:
        """Calculate Moving Average crossover signal."""
        try:
            # Calculate moving averages
            if self.ma_type == 'ema':
                short_ma = ta.ema(prices, length=self.ma_short)
                long_ma = ta.ema(prices, length=self.ma_long)
            else:  # sma
                short_ma = ta.sma(prices, length=self.ma_short)
                long_ma = ta.sma(prices, length=self.ma_long)

            if short_ma is None or long_ma is None or len(short_ma) < 2 or len(long_ma) < 2:
                return {'action': 'hold', 'confidence': 0.0, 'indicator': 'MA', 'value': None}

            current_short = short_ma.iloc[-1]
            current_long = long_ma.iloc[-1]
            prev_short = short_ma.iloc[-2]
            prev_long = long_ma.iloc[-2]

            # Golden cross: short MA crosses above long MA
            if prev_short <= prev_long and current_short > current_long:
                confidence = min((current_short - current_long) / current_long * 10, 1.0)
                return {
                    'action': 'buy',
                    'confidence': confidence,
                    'indicator': 'MA',
                    'value': current_short,
                    'reason': f'{self.ma_type.upper()} golden cross'
                }

            # Death cross: short MA crosses below long MA
            elif prev_short >= prev_long and current_short < current_long:
                confidence = min((current_long - current_short) / current_long * 10, 1.0)
                return {
                    'action': 'sell',
                    'confidence': confidence,
                    'indicator': 'MA',
                    'value': current_short,
                    'reason': f'{self.ma_type.upper()} death cross'
                }

            # Trending: no crossover but momentum
            elif current_short > current_long:
                # Bullish trend
                confidence = min((current_short - current_long) / current_long * 5, 0.5)
                return {
                    'action': 'buy',
                    'confidence': confidence,
                    'indicator': 'MA',
                    'value': current_short,
                    'reason': 'Bullish MA trend'
                }
            else:
                # Bearish trend
                confidence = min((current_long - current_short) / current_long * 5, 0.5)
                return {
                    'action': 'sell',
                    'confidence': confidence,
                    'indicator': 'MA',
                    'value': current_short,
                    'reason': 'Bearish MA trend'
                }

        except Exception as e:
            logger.error(f"Error calculating MA: {e}")
            return {'action': 'hold', 'confidence': 0.0, 'indicator': 'MA', 'value': None}

    def _calculate_bb_signal(self, prices: pd.Series) -> Dict:
        """Calculate Bollinger Bands signal."""
        try:
            bb = ta.bbands(prices, length=self.bb_period, std=self.bb_std)

            if bb is None or len(bb) == 0:
                return {'action': 'hold', 'confidence': 0.0, 'indicator': 'BB', 'value': None}

            current_price = prices.iloc[-1]
            bb_lower = bb[f'BBL_{self.bb_period}_{self.bb_std}.0'].iloc[-1]
            bb_upper = bb[f'BBU_{self.bb_period}_{self.bb_std}.0'].iloc[-1]
            bb_mid = bb[f'BBM_{self.bb_period}_{self.bb_std}.0'].iloc[-1]

            # Price below lower band = oversold = buy
            if current_price < bb_lower:
                confidence = min((bb_lower - current_price) / bb_lower * 5, 1.0)
                return {
                    'action': 'buy',
                    'confidence': confidence,
                    'indicator': 'BB',
                    'value': current_price,
                    'reason': 'Price below lower Bollinger Band'
                }

            # Price above upper band = overbought = sell
            elif current_price > bb_upper:
                confidence = min((current_price - bb_upper) / bb_upper * 5, 1.0)
                return {
                    'action': 'sell',
                    'confidence': confidence,
                    'indicator': 'BB',
                    'value': current_price,
                    'reason': 'Price above upper Bollinger Band'
                }

            else:
                return {'action': 'hold', 'confidence': 0.0, 'indicator': 'BB', 'value': current_price}

        except Exception as e:
            logger.error(f"Error calculating Bollinger Bands: {e}")
            return {'action': 'hold', 'confidence': 0.0, 'indicator': 'BB', 'value': None}

    def _aggregate_signals(self, signals: list, pair: str) -> Signal:
        """
        Aggregate multiple indicator signals into one.

        Args:
            signals: List of signal dictionaries
            pair: Trading pair

        Returns:
            Aggregated Signal
        """
        # Count buy/sell signals
        buy_signals = [s for s in signals if s['action'] == 'buy']
        sell_signals = [s for s in signals if s['action'] == 'sell']

        # Calculate average confidence
        buy_confidence = sum(s['confidence'] for s in buy_signals) / len(signals) if buy_signals else 0.0
        sell_confidence = sum(s['confidence'] for s in sell_signals) / len(signals) if sell_signals else 0.0

        # Determine action
        if self.require_multiple and len(buy_signals) < self.min_confirmations and len(sell_signals) < self.min_confirmations:
            # Not enough confirmations
            action = SignalAction.HOLD
            confidence = 0.0
            reason = f"Insufficient confirmations (buy:{len(buy_signals)}, sell:{len(sell_signals)})"

        elif len(buy_signals) > len(sell_signals):
            action = SignalAction.BUY
            confidence = buy_confidence
            active_indicators = [s['indicator'] for s in buy_signals]
            reason = f"Buy signals from {', '.join(active_indicators)}"

        elif len(sell_signals) > len(buy_signals):
            action = SignalAction.SELL
            confidence = sell_confidence
            active_indicators = [s['indicator'] for s in sell_signals]
            reason = f"Sell signals from {', '.join(active_indicators)}"

        else:
            action = SignalAction.HOLD
            confidence = 0.0
            reason = "Mixed signals, no clear direction"

        logger.debug(f"{pair} Technical: {action.value.upper()} (confidence={confidence:.2f}) - {reason}")

        # Create detailed metadata
        metadata = {
            'indicators': signals,
            'buy_count': len(buy_signals),
            'sell_count': len(sell_signals),
        }

        return Signal(action, confidence, reason, metadata)


# Usage example:
"""
from src.strategies.technical import TechnicalStrategy
from src.utils.config_loader import get_full_config
import pandas as pd

config = get_full_config()
strategy = TechnicalStrategy(config['strategies']['technical'])

# Prepare market data
prices = pd.Series([0.000008, 0.0000081, 0.000008, 0.0000079, ...])  # 50+ prices

market_data = {
    'price': 0.000008,
    'prices': prices,
}

signal = strategy.generate_signal('SHIBUSDT', market_data)
print(signal)  # Signal(BUY, confidence=0.65, RSI oversold, MACD bullish)
"""
