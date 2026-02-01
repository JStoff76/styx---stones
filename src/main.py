"""
Main Trading Bot

Orchestrates all components to run the automated trading system.
"""

import asyncio
import argparse
import signal
import sys
from datetime import datetime
from loguru import logger

from src.utils.logger import setup_logging
from src.utils.config_loader import get_full_config
from src.api.kraken_client import KrakenClient
from src.data.market_data import MarketDataProcessor
from src.strategies.technical import TechnicalStrategy
from src.strategies.volume_momentum import VolumeMomentumStrategy
from src.strategies.signal_aggregator import SignalAggregator
from src.execution.paper_trading import PaperTradingEngine
from src.execution.order_executor import OrderExecutor
from src.risk.risk_manager import RiskManager
from src.portfolio.tracker import PortfolioTracker


class TradingBot:
    """
    Main trading bot orchestrator.

    Coordinates market data, strategies, risk management, and order execution.
    """

    def __init__(self, paper_mode: bool = True, config_path: str = "config/config.yaml"):
        """
        Initialize trading bot.

        Args:
            paper_mode: True for paper trading, False for live trading
            config_path: Path to configuration file
        """
        # Load configuration
        self.config = get_full_config()
        self.paper_mode = paper_mode

        # Setup logging
        setup_logging(self.config["env"]["log_level"])

        mode = "PAPER TRADING (Safe Mode)" if paper_mode else "⚠️  LIVE TRADING"
        logger.warning("=" * 70)
        logger.warning(f"🤖 TRADING BOT STARTING IN {mode} MODE")
        logger.warning("=" * 70)

        # Initialize Kraken API client
        self.kraken_client = KrakenClient(
            api_key=self.config["env"]["kraken_api_key"],
            api_secret=self.config["env"]["kraken_api_secret"],
            tier=self.config["env"]["kraken_api_tier"],
        )

        # Initialize market data processor
        self.market_data = MarketDataProcessor(self.kraken_client, buffer_size=1000)

        # Initialize risk manager
        self.risk_manager = RiskManager(self.config["risk"])

        # Initialize portfolio tracker
        initial_balance = self.config["trading"]["initial_balance"]
        self.portfolio_tracker = PortfolioTracker(initial_balance)

        # Initialize paper trading engine or live trading
        if paper_mode:
            self.paper_engine = PaperTradingEngine(initial_balance)
        else:
            self.paper_engine = None

        # Initialize strategies
        self.strategies = {
            "technical": TechnicalStrategy(self.config["strategies"]["technical"]),
            "volume_momentum": VolumeMomentumStrategy(
                self.config["strategies"]["volume_momentum"]
            ),
        }

        # Initialize signal aggregator
        self.signal_aggregator = SignalAggregator(
            strategies=self.strategies,
            weights=self.config["strategy"]["weights"],
            config=self.config["strategy"],
        )

        # Initialize order executor
        self.order_executor = OrderExecutor(
            risk_manager=self.risk_manager,
            portfolio_tracker=self.portfolio_tracker,
            kraken_client=self.kraken_client if not paper_mode else None,
            paper_engine=self.paper_engine,
            paper_mode=paper_mode,
        )

        # Get trading pairs from config
        self.trading_pairs = self.config["trading"]["pairs"]

        # Bot state
        self.running = False
        self.cycle_count = 0

        logger.info("✅ Trading bot initialized successfully")
        logger.info(f"Trading pairs: {', '.join(self.trading_pairs)}")

    def start(self):
        """Start the trading bot."""
        logger.info("🚀 Starting trading bot...")

        # Test API connection
        if not self.kraken_client.test_connection():
            logger.error("❌ Failed to connect to Kraken API. Exiting.")
            sys.exit(1)

        logger.info("✅ Connected to Kraken API")

        # Set up signal handlers for graceful shutdown
        signal.signal(signal.SIGINT, self._signal_handler)
        signal.signal(signal.SIGTERM, self._signal_handler)

        self.running = True

        # Main trading loop
        while self.running:
            try:
                self._trading_cycle()
                self.cycle_count += 1

                # Sleep for configured interval (default: 60 seconds)
                import time
                time.sleep(60)

            except KeyboardInterrupt:
                logger.info("⚠️  Keyboard interrupt received")
                self.stop()
                break

            except Exception as e:
                logger.error(f"❌ Error in trading cycle: {e}", exc_info=True)
                # Continue running unless it's a critical error
                import time
                time.sleep(5)

    def _trading_cycle(self):
        """
        Execute one trading cycle.

        This is the core loop that:
        1. Updates market data
        2. Generates trading signals
        3. Executes trades
        4. Monitors positions
        5. Records metrics
        """
        logger.info(f"🔄 Trading cycle #{self.cycle_count + 1} started")

        # Check emergency stop
        if self.risk_manager.emergency_stop_triggered:
            logger.critical("🛑 EMERGENCY STOP ACTIVE - Halting trading")
            self.stop()
            return

        # Get current portfolio value
        if self.paper_mode:
            balances = self.paper_engine.get_balance()
            prices = {}
            for pair in self.trading_pairs:
                ticker = self.market_data.update_ticker(pair)
                if ticker and ticker.get("last"):
                    prices[pair] = ticker["last"]

            portfolio_value = self.paper_engine.get_total_value(prices)
        else:
            balances = self.kraken_client.get_balance()
            portfolio_value = sum(balances.values())  # Simplified

        logger.info(f"💰 Portfolio value: ${portfolio_value:.2f}")

        # Update peak portfolio value for drawdown calculation
        self.risk_manager.update_peak_portfolio_value(portfolio_value)

        # Process each trading pair
        for pair in self.trading_pairs:
            try:
                self._process_pair(pair, portfolio_value)
            except Exception as e:
                logger.error(f"Error processing {pair}: {e}", exc_info=True)

        # Record portfolio snapshot
        prices = {pair: self.market_data.get_latest_price(pair) for pair in self.trading_pairs}
        prices = {k: v for k, v in prices.items() if v is not None}
        self.portfolio_tracker.record_portfolio_snapshot(prices)

        # Log risk manager status
        status = self.risk_manager.get_status()
        logger.info(
            f"📊 Risk Status: Daily P&L: ${status['daily_pnl']:.2f}, "
            f"Trades: {status['daily_trade_count']}/{status['max_trades_per_day']}, "
            f"Emergency Stop: {status['emergency_stop']}"
        )

        logger.info(f"✅ Trading cycle #{self.cycle_count + 1} completed\n")

    def _process_pair(self, pair: str, portfolio_value: float):
        """
        Process a single trading pair.

        Args:
            pair: Trading pair to process
            portfolio_value: Current portfolio value
        """
        logger.debug(f"Processing {pair}...")

        # Update market data
        ticker = self.market_data.update_ticker(pair)

        if not ticker or not ticker.get("last"):
            logger.warning(f"No ticker data for {pair}, skipping")
            return

        current_price = ticker["last"]

        # Get price history (for technical indicators)
        prices = self.market_data.get_price_history(pair, periods=200)

        if len(prices) < 50:
            logger.debug(f"Insufficient price history for {pair} ({len(prices)} periods)")
            return

        # Get volume history
        volumes = self.market_data.get_volume_history(pair, periods=50)

        # Prepare market data for strategies
        market_data = {
            "price": current_price,
            "prices": prices,
            "volumes": volumes,
            "ticker": ticker,
        }

        # Generate aggregated signal
        signal = self.signal_aggregator.aggregate_signals(pair, market_data)

        logger.info(
            f"📊 {pair}: ${current_price:.8f} | "
            f"Signal: {signal.action.value.upper()} "
            f"(confidence={signal.confidence:.2f}) | "
            f"{signal.reason}"
        )

        # Execute signal if BUY or SELL
        if signal.action.value != "hold":
            result = self.order_executor.execute_signal(
                signal=signal,
                pair=pair,
                current_price=current_price,
                portfolio_value=portfolio_value,
            )

            if result and result.get("success"):
                logger.info(f"✅ Order executed: {result}")
            elif result:
                logger.warning(f"⚠️  Order failed: {result.get('error')}")

        # Check stop-loss and take-profit for existing positions
        sl_tp_result = self.order_executor.check_stop_loss_take_profit(pair, current_price)

        if sl_tp_result:
            logger.info(f"Position closed: {sl_tp_result}")

    def stop(self):
        """Stop the trading bot gracefully."""
        logger.warning("🛑 Stopping trading bot...")
        self.running = False

        # Get final portfolio summary
        prices = {pair: self.market_data.get_latest_price(pair) for pair in self.trading_pairs}
        prices = {k: v for k, v in prices.items() if v is not None}

        summary = self.portfolio_tracker.get_summary(prices)

        logger.info("=" * 70)
        logger.info("📊 FINAL PORTFOLIO SUMMARY")
        logger.info("=" * 70)
        logger.info(f"Initial Value:    ${summary['initial_value']:.2f}")
        logger.info(f"Final Value:      ${summary['current_value']:.2f}")
        logger.info(f"Total P&L:        ${summary['total_pnl']:.2f} ({summary['total_return_pct']:.2f}%)")
        logger.info(f"Realized P&L:     ${summary['realized_pnl']:.2f}")
        logger.info(f"Unrealized P&L:   ${summary['unrealized_pnl']:.2f}")
        logger.info(f"Total Trades:     {summary['total_trades']}")
        logger.info(f"Win Rate:         {summary['win_rate'] * 100:.1f}%")
        logger.info(f"Open Positions:   {summary['open_positions']}")
        logger.info("=" * 70)

        logger.warning("✅ Trading bot stopped")

    def _signal_handler(self, signum, frame):
        """Handle shutdown signals."""
        logger.warning(f"Received signal {signum}, shutting down...")
        self.stop()
        sys.exit(0)


def main():
    """Main entry point."""
    parser = argparse.ArgumentParser(description="Cryptocurrency Trading Bot")
    parser.add_argument(
        "--mode",
        choices=["paper", "live"],
        default="paper",
        help="Trading mode: paper (simulated) or live (real money)",
    )
    parser.add_argument(
        "--config",
        default="config/config.yaml",
        help="Path to configuration file",
    )

    args = parser.parse_args()

    # Determine paper mode
    paper_mode = args.mode == "paper"

    if not paper_mode:
        # Safety confirmation for live trading
        logger.critical("=" * 70)
        logger.critical("⚠️  WARNING: LIVE TRADING MODE")
        logger.critical("=" * 70)
        logger.critical("You are about to start LIVE TRADING with REAL MONEY.")
        logger.critical("Losses are possible and can be significant.")
        logger.critical("")

        confirmation = input("Type 'I UNDERSTAND THE RISKS' to continue: ")

        if confirmation != "I UNDERSTAND THE RISKS":
            logger.info("Live trading cancelled. Use --mode paper for safe testing.")
            sys.exit(0)

    # Create and start bot
    bot = TradingBot(paper_mode=paper_mode, config_path=args.config)

    try:
        bot.start()
    except KeyboardInterrupt:
        logger.info("Bot interrupted by user")
        bot.stop()
    except Exception as e:
        logger.error(f"Fatal error: {e}", exc_info=True)
        bot.stop()
        sys.exit(1)


if __name__ == "__main__":
    main()


# Usage:
"""
# Paper trading (safe, simulated)
python src/main.py --mode paper

# Live trading (real money - requires API keys and confirmation)
python src/main.py --mode live

# Custom config file
python src/main.py --mode paper --config my_config.yaml
"""
