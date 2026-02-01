# Cryptocurrency Trading Bot

A professional-grade automated cryptocurrency trading bot with comprehensive risk management, multiple strategies, and paper trading support.

## ⚠️ IMPORTANT DISCLAIMER

**THIS SOFTWARE IS FOR EDUCATIONAL AND TESTING PURPOSES ONLY.**

- Cryptocurrency trading carries significant risk
- You can lose all your invested capital
- Past performance does not guarantee future results
- Always test thoroughly in paper trading mode before considering live trading
- The developers are not responsible for any financial losses

## 🎯 Features

### Core Functionality
- ✅ **Automated Trading**: Fully automated buy/sell execution based on technical analysis
- ✅ **Multiple Strategies**: Technical indicators (RSI, MACD, MA, Bollinger Bands) + Volume/Momentum analysis
- ✅ **Paper Trading**: Risk-free testing with simulated orders
- ✅ **Risk Management**: 5 layers of capital protection
- ✅ **Real-time Data**: Live market data from Kraken exchange
- ✅ **Performance Metrics**: Professional analytics (Sharpe ratio, drawdown, win rate, etc.)

### Safety Features
1. **Position Size Limits**: Maximum 2% of portfolio per trade (configurable)
2. **Stop-Loss**: Automatic exit at -3% loss
3. **Take-Profit**: Automatic exit at +10% gain
4. **Daily Loss Limit**: Stops trading if down 10% in one day
5. **Maximum Drawdown**: Emergency stop at 20% portfolio decline
6. **Trade Cooldown**: 15-minute minimum between trades per pair
7. **Emergency Stop**: Manual shutdown script included

## 📋 Prerequisites

- **Python 3.13+** (or 3.11+)
- **Kraken Account** (for live trading or API data)
- **API Keys** (optional for paper trading with real data)

## 🚀 Quick Start

### 1. Installation

```bash
# Clone or navigate to the project directory
cd styx---stones-1

# Create virtual environment
python3 -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt
```

### 2. Configuration

```bash
# Copy environment template
cp .env.example .env

# Edit .env with your settings
nano .env  # or code .env, vim .env, etc.
```

**For Paper Trading (Recommended Start):**
```env
KRAKEN_API_KEY=your_key_here  # Optional for paper trading
KRAKEN_API_SECRET=your_secret_here  # Optional for paper trading
PAPER_TRADING=true
LOG_LEVEL=INFO
```

### 3. Run Paper Trading

```bash
# Start the bot in paper trading mode (SAFE - no real money)
python src/main.py --mode paper
```

The bot will:
- Connect to Kraken for real market data
- Analyze SHIB, DOGE, and other configured pairs
- Generate buy/sell signals
- Execute simulated trades (no real money)
- Track performance

Press `Ctrl+C` to stop.

## 📖 Usage

### Paper Trading (Recommended)

```bash
python src/main.py --mode paper
```

**Perfect for:**
- Testing strategies
- Learning how the bot works
- Validating configuration
- Building confidence

### Live Trading (⚠️ EXTREME CAUTION)

```bash
python src/main.py --mode live
```

**Before going live, ensure:**
- [ ] 2+ weeks of successful paper trading
- [ ] Positive paper trading P&L
- [ ] You understand all risks
- [ ] API keys are properly configured
- [ ] You can afford to lose the capital
- [ ] Start with minimal capital ($100-500 max)

## 🛠️ Configuration

### Main Config: `config/config.yaml`

```yaml
trading:
  pairs:  # Trading pairs to monitor
    - SHIBUSDT
    - DOGEUSD

risk:
  max_position_size_pct: 2.0    # Max 2% per trade
  stop_loss_pct: 3.0            # Stop loss at -3%
  take_profit_pct: 10.0         # Take profit at +10%
  max_daily_loss_pct: 10.0      # Daily loss limit
  max_drawdown_pct: 20.0        # Maximum drawdown
  cooldown_minutes: 15          # Cooldown between trades

strategy:
  weights:  # Strategy weights (must sum to 1.0)
    technical: 0.5
    sentiment: 0.3
    volume_momentum: 0.2

  buy_threshold: 0.7    # Only buy if confidence > 0.7
  sell_threshold: -0.7  # Only sell if confidence < -0.7
```

### Strategy Config: `config/strategies.yaml`

Customize technical indicators:
- RSI periods and thresholds
- MACD parameters
- Moving average periods
- Bollinger Bands settings
- Volume spike thresholds

## 🔧 Advanced Features

### Emergency Stop

If something goes wrong:

```bash
python scripts/emergency_stop.py
```

This will:
1. Cancel all open orders
2. Display current positions
3. Optionally close all positions

### Performance Analysis

After running the bot, analyze performance:

```bash
# View trade logs
cat logs/trades/trades_$(date +%Y-%m-%d).log

# View error logs
cat logs/errors/error_$(date +%Y-%m-%d).log

# View performance metrics
cat logs/performance/perf_$(date +%Y-%m-%d).log
```

### Testing

```bash
# Run all tests
pytest tests/ -v

# Run specific test suite
pytest tests/test_risk/ -v

# Run with coverage
pytest --cov=src tests/
```

## 📊 Strategy Overview

### Technical Analysis Strategy
- **RSI**: Detects overbought (>70) and oversold (<30) conditions
- **MACD**: Identifies trend changes via crossovers
- **Moving Averages**: Golden cross (bullish) and death cross (bearish)
- **Bollinger Bands**: Volatility breakouts

### Volume/Momentum Strategy
- **Volume Spikes**: Detects 2x+ average volume (great for meme coins)
- **Rate of Change**: Measures price momentum
- **Combined Signals**: Requires both volume AND momentum for high confidence

### Signal Aggregation
- Weighted voting across all strategies
- Requires multiple confirmations (default: 2+ strategies)
- Confidence thresholding (0.7 for buy, -0.7 for sell)

## 📁 Project Structure

```
styx---stones-1/
├── src/
│   ├── api/                 # Kraken API client
│   ├── data/                # Market data processing
│   ├── strategies/          # Trading strategies
│   ├── execution/           # Order execution & paper trading
│   ├── risk/                # Risk management
│   ├── portfolio/           # Portfolio tracking & metrics
│   ├── utils/               # Logging & config
│   └── main.py              # Main bot orchestrator
├── config/
│   ├── config.yaml          # Main configuration
│   └── strategies.yaml      # Strategy parameters
├── scripts/
│   └── emergency_stop.py    # Emergency shutdown
├── tests/                   # Unit tests
├── logs/                    # Log files (auto-created)
├── data/                    # Historical data (auto-created)
├── requirements.txt         # Python dependencies
└── .env.example             # Environment template
```

## 🔐 Security Best Practices

1. **Never commit `.env`** - Contains sensitive API keys
2. **Use IP whitelisting** - Restrict API access to your IP
3. **Disable withdrawals** - API keys should NOT have withdrawal permissions
4. **Start small** - Test with minimal capital first
5. **Monitor closely** - Watch the bot especially during first few days
6. **Rotate keys** - Periodically regenerate API keys

## 📈 Monitoring

The bot logs everything:

- **Console**: Real-time trading activity
- **logs/trades/**: All executed trades (JSON format)
- **logs/errors/**: Error messages and stack traces
- **logs/performance/**: Portfolio snapshots and metrics

### Key Metrics to Watch
- Total P&L (profit and loss)
- Win rate (% of profitable trades)
- Sharpe ratio (risk-adjusted returns)
- Maximum drawdown
- Daily P&L

## 🐛 Troubleshooting

### Bot won't start
- Check `.env` file exists and has valid format
- Verify Python version: `python --version` (need 3.11+)
- Ensure all dependencies installed: `pip install -r requirements.txt`

### API connection fails
- Verify API keys in `.env`
- Check IP whitelist on Kraken
- Test connection: `python -c "from src.api.kraken_client import KrakenClient; KrakenClient().test_connection()"`

### No trading signals
- Check if enough price history (need 50+ data points)
- Verify trading pairs in `config/config.yaml`
- Lower confidence thresholds in config (try 0.5 instead of 0.7)
- Check logs for strategy errors

### Trades being rejected
- Risk manager may be blocking (check position size limits)
- Insufficient balance
- Cooldown period active
- Daily trade limit reached

## 🧪 Testing Checklist

Before live trading:

- [ ] Run in paper mode for 2+ weeks minimum
- [ ] Verify all tests pass: `pytest tests/ -v`
- [ ] Check paper trading is profitable
- [ ] Confirm risk limits are working (stop-loss, daily limits)
- [ ] Test emergency stop script
- [ ] Review all configuration settings
- [ ] Start with minimal capital ($100-500 max)
- [ ] Monitor constantly for first 48 hours

## 📚 Additional Resources

- **Kraken API Docs**: https://docs.kraken.com/rest/
- **Technical Analysis**: https://www.investopedia.com/technical-analysis-4689657
- **Risk Management**: https://www.investopedia.com/risk-management-4689745

## 🤝 Support

This is an educational project. For issues or questions:
1. Review the code and documentation
2. Check logs for error messages
3. Test components individually
4. Verify configuration settings

## ⚖️ License

Educational use only. Use at your own risk.

## 🎓 Learning Resources

Want to understand the bot better?

1. **Start with demos**:
   ```bash
   python demo_phase2.py  # Risk management demo
   ```

2. **Read the code** in this order:
   - `src/api/kraken_client.py` - API communication
   - `src/risk/risk_manager.py` - Risk controls
   - `src/strategies/technical.py` - Trading logic
   - `src/main.py` - How it all fits together

3. **Experiment with config**:
   - Modify risk parameters
   - Adjust strategy weights
   - Change confidence thresholds
   - Test with different pairs

## 🚦 Status

✅ **Complete & Functional** - All 4 phases implemented
- Phase 1: Foundation ✅
- Phase 2: Risk Management & Paper Trading ✅
- Phase 3: Data & Strategies ✅
- Phase 4: Main Trading Loop ✅

**Next Steps**: Test extensively in paper mode!

---

**Remember**: This bot trades with real market data. In paper mode, no real money is at risk. In live mode, YOU CAN LOSE MONEY. Always test thoroughly before considering live trading.

Good luck, and trade safely! 🚀
