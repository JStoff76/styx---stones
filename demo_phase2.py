"""
Phase 2 Demo: Risk Management & Paper Trading

Demonstrates the complete risk management and paper trading system.
"""

from src.risk.risk_manager import RiskManager, Order, Position
from src.risk.position_sizer import PositionSizer
from src.execution.paper_trading import PaperTradingEngine
from src.portfolio.tracker import PortfolioTracker, Trade
from src.portfolio.metrics import PerformanceMetrics
from src.utils.logger import setup_logging
from src.utils.config_loader import get_full_config
from datetime import datetime

# Setup logging
setup_logging(log_level="INFO")

print("=" * 70)
print("PHASE 2 DEMO: Risk Management & Paper Trading")
print("=" * 70)

# Load configuration
config = get_full_config()

# Initialize components
print("\n1️⃣  Initializing Components...")
risk_manager = RiskManager(config["risk"])
position_sizer = PositionSizer(config["risk"])
paper_engine = PaperTradingEngine({"USD": 10000})
portfolio_tracker = PortfolioTracker({"USD": 10000})

print(f"\n✅ Components initialized with $10,000 starting capital")

# Demo 1: Position Sizing
print("\n" + "=" * 70)
print("2️⃣  Position Sizing Demo")
print("=" * 70)

portfolio_value = 10000
confidence = 0.75

size_fixed = position_sizer.fixed_percentage(portfolio_value, percentage=1.5)
size_confidence = position_sizer.confidence_based(portfolio_value, confidence)
size_kelly = position_sizer.kelly_criterion(
    portfolio_value, win_rate=0.55, avg_win=100, avg_loss=50
)

print(f"\nPortfolio Value: ${portfolio_value:,.2f}")
print(f"Signal Confidence: {confidence:.2f}")
print(f"\nPosition Sizing Results:")
print(f"  Fixed (1.5%):        ${size_fixed:.2f}")
print(f"  Confidence-based:    ${size_confidence:.2f}")
print(f"  Kelly Criterion:     ${size_kelly:.2f}")

# Demo 2: Risk Manager Validation
print("\n" + "=" * 70)
print("3️⃣  Risk Manager Validation Demo")
print("=" * 70)

# Good trade (should pass)
good_order = Order(
    pair="SHIBUSDT",
    side="buy",
    amount=1000000,
    price=0.000008,
    value=8.0,  # $8 = 0.08% of portfolio
)

print(f"\nValidating GOOD order: BUY 1M SHIB @ $0.000008 (${good_order.value:.2f})")
is_valid = risk_manager.validate_trade(good_order, portfolio_value, available_balance=9900)
print(f"Result: {'✅ APPROVED' if is_valid else '❌ REJECTED'}")

# Bad trade (too large, should fail)
bad_order = Order(
    pair="SHIBUSDT",
    side="buy",
    amount=50000000,
    price=0.000008,
    value=400.0,  # $400 = 4% of portfolio (exceeds 2% limit)
)

print(f"\nValidating BAD order: BUY 50M SHIB @ $0.000008 (${bad_order.value:.2f})")
is_valid = risk_manager.validate_trade(bad_order, portfolio_value, available_balance=9900)
print(f"Result: {'✅ APPROVED' if is_valid else '❌ REJECTED'}")

# Demo 3: Paper Trading Simulation
print("\n" + "=" * 70)
print("4️⃣  Paper Trading Simulation")
print("=" * 70)

print("\nSimulating 3 trades...")

# Trade 1: Buy SHIB
print("\n📝 Trade 1: BUY 1M SHIB @ $0.000008")
order1 = paper_engine.place_order(
    pair="SHIBUSDT",
    side="buy",
    amount=1000000,
    order_type="market",
    current_market_price=0.000008,
)

# Trade 2: Sell half at profit
print("\n📝 Trade 2: SELL 500K SHIB @ $0.00001 (25% profit)")
order2 = paper_engine.place_order(
    pair="SHIBUSDT",
    side="sell",
    amount=500000,
    order_type="market",
    current_market_price=0.00001,
)

# Trade 3: Sell rest at loss
print("\n📝 Trade 3: SELL 500K SHIB @ $0.000007 (12.5% loss)")
order3 = paper_engine.place_order(
    pair="SHIBUSDT",
    side="sell",
    amount=500000,
    order_type="market",
    current_market_price=0.000007,
)

# Check final balance
final_balance = paper_engine.get_balance()
print(f"\n💰 Final Balance: ${final_balance.get('USD', 0):.2f}")

# Calculate P&L
pnl = paper_engine.get_pnl({"SHIB": 0.000007})
print(f"📊 Total P&L: ${pnl:.2f} ({pnl/10000*100:.2f}%)")

# Demo 4: Stop-Loss/Take-Profit
print("\n" + "=" * 70)
print("5️⃣  Stop-Loss & Take-Profit Demo")
print("=" * 70)

position = Position(
    pair="SHIBUSDT",
    side="buy",
    amount=1000000,
    entry_price=0.000008,
    entry_time=datetime.now(),
)

print(f"\nPosition: BUY 1M SHIB @ ${position.entry_price:.8f}")

# Test stop-loss
current_price_loss = 0.0000075  # -6.25% (triggers stop-loss at -3%)
should_stop = risk_manager.should_stop_loss(position, current_price_loss)
print(f"\nPrice drops to ${current_price_loss:.8f} (-6.25%)")
print(f"Stop-loss triggered: {'🛑 YES' if should_stop else '✅ NO'}")

# Test take-profit
current_price_profit = 0.000009  # +12.5% (triggers take-profit at +10%)
should_profit = risk_manager.should_take_profit(position, current_price_profit)
print(f"\nPrice rises to ${current_price_profit:.8f} (+12.5%)")
print(f"Take-profit triggered: {'💰 YES' if should_profit else '✅ NO'}")

# Demo 5: Performance Metrics
print("\n" + "=" * 70)
print("6️⃣  Performance Metrics Demo")
print("=" * 70)

# Simulate portfolio value history
portfolio_values = [10000, 10200, 10150, 10400, 10350, 10600, 10550]

# Simulate trades
trades = [
    {"pnl": 200},
    {"pnl": -50},
    {"pnl": 250},
    {"pnl": -50},
    {"pnl": 250},
]

metrics = PerformanceMetrics.calculate_all_metrics(
    portfolio_values=portfolio_values, trades=trades, risk_free_rate=0.02
)

print(f"\n📈 Performance Metrics:")
print(f"  Total Return:      {metrics['total_return_pct']:.2f}%")
print(f"  Sharpe Ratio:      {metrics['sharpe_ratio']:.2f}")
print(f"  Max Drawdown:      {metrics['max_drawdown_pct']:.2f}%")
print(f"  Win Rate:          {metrics['win_rate_pct']:.2f}%")
print(f"  Profit Factor:     {metrics['profit_factor']:.2f}")
print(f"  Avg Win:           ${metrics['avg_win']:.2f}")
print(f"  Avg Loss:          ${metrics['avg_loss']:.2f}")

print("\n" + "=" * 70)
print("✅ PHASE 2 DEMO COMPLETE!")
print("=" * 70)
print("\nAll risk management and paper trading systems are operational.")
print("You can now safely test trading strategies without risking real money.")
