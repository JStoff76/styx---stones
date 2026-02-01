"""
Logging configuration for the trading bot.

Provides structured logging with file rotation and different log levels
for trades, errors, and performance metrics.
"""

from loguru import logger
import sys
import os
from pathlib import Path


def setup_logging(log_level: str = "INFO", log_dir: str = "logs"):
    """
    Configure structured logging with file rotation.

    Args:
        log_level: Logging level (DEBUG, INFO, WARNING, ERROR, CRITICAL)
        log_dir: Directory to store log files

    Returns:
        Configured logger instance
    """
    # Create log directories if they don't exist
    base_log_dir = Path(log_dir)
    (base_log_dir / "errors").mkdir(parents=True, exist_ok=True)
    (base_log_dir / "trades").mkdir(parents=True, exist_ok=True)
    (base_log_dir / "performance").mkdir(parents=True, exist_ok=True)

    # Remove default handler
    logger.remove()

    # Console logging (colored, human-readable)
    logger.add(
        sys.stdout,
        level=log_level,
        format="<green>{time:YYYY-MM-DD HH:mm:ss}</green> | <level>{level: <8}</level> | <cyan>{name}</cyan>:<cyan>{function}</cyan>:<cyan>{line}</cyan> - <level>{message}</level>",
        colorize=True,
    )

    # Error logs (detailed, with traceback)
    logger.add(
        str(base_log_dir / "errors" / "error_{time:YYYY-MM-DD}.log"),
        level="ERROR",
        rotation="1 day",
        retention="30 days",
        compression="zip",
        format="{time:YYYY-MM-DD HH:mm:ss.SSS} | {level: <8} | {name}:{function}:{line} - {message}",
        backtrace=True,
        diagnose=True,
    )

    # Trade logs (structured JSON for analysis)
    logger.add(
        str(base_log_dir / "trades" / "trades_{time:YYYY-MM-DD}.log"),
        level="INFO",
        filter=lambda record: "TRADE" in record["extra"],
        rotation="1 day",
        retention="90 days",
        compression="zip",
        serialize=True,  # JSON format
    )

    # Performance logs (structured JSON)
    logger.add(
        str(base_log_dir / "performance" / "perf_{time:YYYY-MM-DD}.log"),
        level="INFO",
        filter=lambda record: "PERF" in record["extra"],
        rotation="1 day",
        retention="90 days",
        compression="zip",
        serialize=True,  # JSON format
    )

    # General info logs (human-readable)
    logger.add(
        str(base_log_dir / "bot_{time:YYYY-MM-DD}.log"),
        level="INFO",
        rotation="1 day",
        retention="30 days",
        compression="zip",
        format="{time:YYYY-MM-DD HH:mm:ss} | {level: <8} | {name}:{function} - {message}",
    )

    logger.info(f"Logging configured with level: {log_level}")
    return logger


def log_trade(action: str, pair: str, amount: float, price: float, **kwargs):
    """
    Log a trade execution with structured data.

    Args:
        action: Trade action (BUY, SELL)
        pair: Trading pair (e.g., SHIBUSDT)
        amount: Trade amount
        price: Execution price
        **kwargs: Additional trade details (order_id, confidence, etc.)
    """
    trade_data = {
        "action": action,
        "pair": pair,
        "amount": amount,
        "price": price,
        "value": amount * price,
        **kwargs,
    }

    logger.bind(TRADE=True).info(trade_data)


def log_performance(portfolio_value: float, pnl: float, **kwargs):
    """
    Log performance metrics.

    Args:
        portfolio_value: Current total portfolio value
        pnl: Profit and loss
        **kwargs: Additional metrics (win_rate, sharpe_ratio, etc.)
    """
    perf_data = {
        "portfolio_value": portfolio_value,
        "pnl": pnl,
        **kwargs,
    }

    logger.bind(PERF=True).info(perf_data)


# Usage examples:
"""
from src.utils.logger import setup_logging, log_trade, log_performance, logger

# Setup logging
setup_logging(log_level="INFO")

# Regular logging
logger.info("Bot started")
logger.warning("High volatility detected")
logger.error("API connection failed")

# Trade logging
log_trade(
    action="BUY",
    pair="SHIBUSDT",
    amount=1000,
    price=0.000008,
    order_id="12345",
    signal_confidence=0.85,
    strategy="technical"
)

# Performance logging
log_performance(
    portfolio_value=10500.0,
    pnl=500.0,
    win_rate=0.65,
    sharpe_ratio=1.5,
    max_drawdown=0.08
)
"""
