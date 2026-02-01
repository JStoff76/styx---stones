"""
Order Executor

Bridges trading signals to actual order execution.
Handles both paper trading and live trading modes.
"""

from typing import Dict, Optional
from datetime import datetime
from loguru import logger

from src.risk.risk_manager import RiskManager, Order
from src.execution.paper_trading import PaperTradingEngine
from src.api.kraken_client import KrakenClient
from src.portfolio.tracker import PortfolioTracker, Trade
from src.strategies.base_strategy import Signal, SignalAction


class OrderExecutor:
    """
    Executes trading orders with validation and tracking.

    Supports both paper trading (simulated) and live trading modes.
    """

    def __init__(
        self,
        risk_manager: RiskManager,
        portfolio_tracker: PortfolioTracker,
        kraken_client: Optional[KrakenClient] = None,
        paper_engine: Optional[PaperTradingEngine] = None,
        paper_mode: bool = True,
    ):
        """
        Initialize order executor.

        Args:
            risk_manager: RiskManager instance
            portfolio_tracker: PortfolioTracker instance
            kraken_client: KrakenClient for live trading (optional)
            paper_engine: PaperTradingEngine for paper trading (optional)
            paper_mode: True for paper trading, False for live trading
        """
        self.risk_manager = risk_manager
        self.portfolio_tracker = portfolio_tracker
        self.kraken_client = kraken_client
        self.paper_engine = paper_engine
        self.paper_mode = paper_mode

        # Validate setup
        if not paper_mode and kraken_client is None:
            raise ValueError("KrakenClient required for live trading mode")

        if paper_mode and paper_engine is None:
            raise ValueError("PaperTradingEngine required for paper trading mode")

        mode = "PAPER TRADING" if paper_mode else "⚠️  LIVE TRADING"
        logger.warning(f"Order executor initialized in {mode} mode")

    def execute_signal(
        self, signal: Signal, pair: str, current_price: float, portfolio_value: float
    ) -> Optional[Dict]:
        """
        Execute a trading signal.

        Args:
            signal: Trading signal from strategy
            pair: Trading pair
            current_price: Current market price
            portfolio_value: Current portfolio value

        Returns:
            Execution result dictionary or None if not executed
        """
        # Only execute BUY or SELL signals
        if signal.action == SignalAction.HOLD:
            logger.debug(f"{pair}: HOLD signal, no action taken")
            return None

        # Determine trade side
        side = "buy" if signal.action == SignalAction.BUY else "sell"

        # Calculate position size
        position_size_usd = self.risk_manager.calculate_position_size(
            signal.confidence, portfolio_value
        )

        # Calculate amount of crypto to buy/sell
        amount = position_size_usd / current_price

        # Create order object
        order = Order(
            pair=pair,
            side=side,
            amount=amount,
            price=current_price,
            order_type="limit",  # Use limit orders to control slippage
            value=position_size_usd,
        )

        # Get available balance
        if self.paper_mode:
            balances = self.paper_engine.get_balance()
            available_balance = balances.get("USD", 0.0)
        else:
            balances = self.kraken_client.get_balance()
            available_balance = balances.get("ZUSD", 0.0)

        # Validate with risk manager
        if not self.risk_manager.validate_trade(order, portfolio_value, available_balance):
            logger.warning(f"❌ Trade rejected by risk manager: {side.upper()} {pair}")
            return None

        # Execute the trade
        if side == "buy":
            result = self._execute_buy(order, pair, current_price)
        else:
            result = self._execute_sell(order, pair, current_price)

        # Record trade if successful
        if result and result.get("success"):
            self.risk_manager.record_trade(pair)

            # Update portfolio tracker
            trade = Trade(
                trade_id=result.get("order_id", "unknown"),
                pair=pair,
                side=side,
                amount=amount,
                price=current_price,
                value=position_size_usd,
                timestamp=datetime.now(),
                pnl=None,  # Will be calculated on close
            )
            self.portfolio_tracker.add_trade(trade)

            # Update position
            self.portfolio_tracker.update_position(
                pair=pair,
                side=side,
                amount=amount,
                entry_price=current_price,
            )

        return result

    def _execute_buy(self, order: Order, pair: str, current_price: float) -> Dict:
        """
        Execute a buy order.

        Args:
            order: Order to execute
            pair: Trading pair
            current_price: Current market price

        Returns:
            Execution result
        """
        logger.info(
            f"📈 EXECUTING BUY: {order.amount:.8f} {pair} @ ${current_price:.8f} "
            f"(${order.value:.2f})"
        )

        try:
            if self.paper_mode:
                # Paper trading
                paper_order = self.paper_engine.place_order(
                    pair=pair,
                    side="buy",
                    amount=order.amount,
                    order_type="market",
                    current_market_price=current_price,
                )

                return {
                    "success": True,
                    "order_id": paper_order.order_id,
                    "pair": pair,
                    "side": "buy",
                    "amount": order.amount,
                    "price": current_price,
                    "value": order.value,
                    "mode": "paper",
                }

            else:
                # Live trading
                result = self.kraken_client.place_order(
                    pair=pair,
                    order_type="limit",
                    side="buy",
                    volume=order.amount,
                    price=current_price,
                    validate=False,  # Set to True to validate only
                )

                return {
                    "success": True,
                    "order_id": result.get("txid", ["unknown"])[0],
                    "pair": pair,
                    "side": "buy",
                    "amount": order.amount,
                    "price": current_price,
                    "value": order.value,
                    "mode": "live",
                    "kraken_result": result,
                }

        except Exception as e:
            logger.error(f"❌ Error executing BUY order: {e}")
            return {"success": False, "error": str(e)}

    def _execute_sell(self, order: Order, pair: str, current_price: float) -> Dict:
        """
        Execute a sell order.

        Args:
            order: Order to execute
            pair: Trading pair
            current_price: Current market price

        Returns:
            Execution result
        """
        logger.info(
            f"📉 EXECUTING SELL: {order.amount:.8f} {pair} @ ${current_price:.8f} "
            f"(${order.value:.2f})"
        )

        try:
            if self.paper_mode:
                # Paper trading
                paper_order = self.paper_engine.place_order(
                    pair=pair,
                    side="sell",
                    amount=order.amount,
                    order_type="market",
                    current_market_price=current_price,
                )

                return {
                    "success": True,
                    "order_id": paper_order.order_id,
                    "pair": pair,
                    "side": "sell",
                    "amount": order.amount,
                    "price": current_price,
                    "value": order.value,
                    "mode": "paper",
                }

            else:
                # Live trading
                result = self.kraken_client.place_order(
                    pair=pair,
                    order_type="limit",
                    side="sell",
                    volume=order.amount,
                    price=current_price,
                    validate=False,
                )

                return {
                    "success": True,
                    "order_id": result.get("txid", ["unknown"])[0],
                    "pair": pair,
                    "side": "sell",
                    "amount": order.amount,
                    "price": current_price,
                    "value": order.value,
                    "mode": "live",
                    "kraken_result": result,
                }

        except Exception as e:
            logger.error(f"❌ Error executing SELL order: {e}")
            return {"success": False, "error": str(e)}

    def check_stop_loss_take_profit(
        self, pair: str, current_price: float
    ) -> Optional[Dict]:
        """
        Check if stop-loss or take-profit should trigger for a position.

        Args:
            pair: Trading pair
            current_price: Current market price

        Returns:
            Execution result if triggered, None otherwise
        """
        # Get current position
        position = self.portfolio_tracker.get_position(pair)

        if position is None:
            return None

        # Convert to risk manager Position for checking
        from src.risk.risk_manager import Position as RiskPosition

        risk_position = RiskPosition(
            pair=position.pair,
            side=position.side,
            amount=position.amount,
            entry_price=position.entry_price,
            entry_time=position.entry_time,
        )

        # Check stop-loss
        if self.risk_manager.should_stop_loss(risk_position, current_price):
            logger.warning(f"🛑 Stop-loss triggered for {pair}")

            # Close position
            return self._close_position(pair, current_price, reason="stop-loss")

        # Check take-profit
        if self.risk_manager.should_take_profit(risk_position, current_price):
            logger.info(f"💰 Take-profit triggered for {pair}")

            # Close position
            return self._close_position(pair, current_price, reason="take-profit")

        return None

    def _close_position(
        self, pair: str, current_price: float, reason: str
    ) -> Dict:
        """
        Close an open position.

        Args:
            pair: Trading pair
            current_price: Current market price
            reason: Reason for closing

        Returns:
            Execution result
        """
        position = self.portfolio_tracker.get_position(pair)

        if position is None:
            logger.warning(f"Cannot close position for {pair}: no position found")
            return {"success": False, "error": "No position"}

        # Determine opposite side
        close_side = "sell" if position.side == "buy" else "buy"

        # Create order
        order = Order(
            pair=pair,
            side=close_side,
            amount=position.amount,
            price=current_price,
            order_type="market",
            value=position.amount * current_price,
        )

        # Execute close
        if close_side == "sell":
            result = self._execute_sell(order, pair, current_price)
        else:
            result = self._execute_buy(order, pair, current_price)

        # Calculate P&L
        if position.side == "buy":
            pnl = (current_price - position.entry_price) * position.amount
        else:
            pnl = (position.entry_price - current_price) * position.amount

        # Update risk manager
        self.risk_manager.update_daily_pnl(pnl)

        # Close position in tracker
        self.portfolio_tracker.close_position(pair)

        logger.info(
            f"Position closed: {pair} ({reason}) - P&L: ${pnl:.2f}"
        )

        if result:
            result["pnl"] = pnl
            result["reason"] = reason

        return result


# Usage example:
"""
from src.execution.order_executor import OrderExecutor
from src.risk.risk_manager import RiskManager
from src.portfolio.tracker import PortfolioTracker
from src.execution.paper_trading import PaperTradingEngine
from src.strategies.base_strategy import Signal, SignalAction

# Initialize components
risk_manager = RiskManager(config['risk'])
portfolio_tracker = PortfolioTracker({'USD': 10000})
paper_engine = PaperTradingEngine({'USD': 10000})

# Create executor in paper trading mode
executor = OrderExecutor(
    risk_manager=risk_manager,
    portfolio_tracker=portfolio_tracker,
    paper_engine=paper_engine,
    paper_mode=True
)

# Execute a signal
signal = Signal(SignalAction.BUY, confidence=0.75)
result = executor.execute_signal(
    signal=signal,
    pair='SHIBUSDT',
    current_price=0.000008,
    portfolio_value=10000
)

print(result)  # {'success': True, 'order_id': '...', ...}
"""
