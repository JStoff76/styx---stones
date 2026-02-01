"""
Configuration loader for YAML config files.

Provides utilities to load and validate configuration files.
"""

import yaml
from pathlib import Path
from typing import Dict, Any
import os
from dotenv import load_dotenv


def load_config(config_path: str = "config/config.yaml") -> Dict[str, Any]:
    """
    Load configuration from YAML file.

    Args:
        config_path: Path to the config YAML file

    Returns:
        Dictionary containing configuration

    Raises:
        FileNotFoundError: If config file doesn't exist
        yaml.YAMLError: If config file is invalid YAML
    """
    path = Path(config_path)

    if not path.exists():
        raise FileNotFoundError(f"Config file not found: {config_path}")

    with open(path, "r") as f:
        try:
            config = yaml.safe_load(f)
            return config if config else {}
        except yaml.YAMLError as e:
            raise yaml.YAMLError(f"Invalid YAML in config file: {e}")


def load_strategies_config(
    strategies_path: str = "config/strategies.yaml",
) -> Dict[str, Any]:
    """
    Load strategy configurations from YAML file.

    Args:
        strategies_path: Path to the strategies YAML file

    Returns:
        Dictionary containing strategy configurations
    """
    return load_config(strategies_path)


def load_env_config() -> Dict[str, str]:
    """
    Load environment variables from .env file.

    Returns:
        Dictionary containing environment variables
    """
    # Load .env file
    load_dotenv()

    # Extract relevant env vars
    env_config = {
        "kraken_api_key": os.getenv("KRAKEN_API_KEY", ""),
        "kraken_api_secret": os.getenv("KRAKEN_API_SECRET", ""),
        "kraken_api_tier": os.getenv("KRAKEN_API_TIER", "starter"),
        "paper_trading": os.getenv("PAPER_TRADING", "true").lower() == "true",
        "emergency_stop": os.getenv("EMERGENCY_STOP", "false").lower() == "true",
        "log_level": os.getenv("LOG_LEVEL", "INFO"),
        "enable_email_alerts": os.getenv("ENABLE_EMAIL_ALERTS", "false").lower()
        == "true",
        "enable_sms_alerts": os.getenv("ENABLE_SMS_ALERTS", "false").lower()
        == "true",
        "database_url": os.getenv("DATABASE_URL", "sqlite:///data/trading_bot.db"),
    }

    return env_config


def validate_config(config: Dict[str, Any]) -> bool:
    """
    Validate configuration structure and values.

    Args:
        config: Configuration dictionary to validate

    Returns:
        True if valid

    Raises:
        ValueError: If configuration is invalid
    """
    # Check required top-level keys
    required_keys = ["trading", "risk", "strategy"]
    for key in required_keys:
        if key not in config:
            raise ValueError(f"Missing required config section: {key}")

    # Validate trading config
    trading = config["trading"]
    if "pairs" not in trading or not trading["pairs"]:
        raise ValueError("At least one trading pair must be specified")

    # Validate risk config
    risk = config["risk"]
    required_risk_params = [
        "max_position_size_pct",
        "stop_loss_pct",
        "take_profit_pct",
        "max_daily_loss_pct",
        "max_drawdown_pct",
    ]
    for param in required_risk_params:
        if param not in risk:
            raise ValueError(f"Missing required risk parameter: {param}")

        # Check that percentages are positive
        if risk[param] <= 0:
            raise ValueError(f"Risk parameter {param} must be positive")

    # Validate strategy config
    strategy = config["strategy"]
    if "weights" not in strategy:
        raise ValueError("Strategy weights must be specified")

    # Check that weights sum to 1.0 (approximately)
    weights = strategy["weights"]
    weight_sum = sum(weights.values())
    if not (0.99 <= weight_sum <= 1.01):
        raise ValueError(f"Strategy weights must sum to 1.0 (got {weight_sum})")

    # Validate thresholds
    if "buy_threshold" not in strategy or "sell_threshold" not in strategy:
        raise ValueError("Buy and sell thresholds must be specified")

    return True


def validate_env_config(env_config: Dict[str, str]) -> bool:
    """
    Validate environment configuration.

    Args:
        env_config: Environment configuration dictionary

    Returns:
        True if valid

    Raises:
        ValueError: If environment configuration is invalid
    """
    # Check for API credentials if not in paper trading mode
    if not env_config["paper_trading"]:
        if not env_config["kraken_api_key"] or not env_config["kraken_api_secret"]:
            raise ValueError(
                "Kraken API credentials must be set for live trading. "
                "Set KRAKEN_API_KEY and KRAKEN_API_SECRET in .env file."
            )

    # Validate log level
    valid_log_levels = ["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"]
    if env_config["log_level"] not in valid_log_levels:
        raise ValueError(
            f"Invalid log level: {env_config['log_level']}. "
            f"Must be one of {valid_log_levels}"
        )

    return True


def get_full_config() -> Dict[str, Any]:
    """
    Load and combine all configurations (YAML + ENV).

    Returns:
        Dictionary containing complete configuration
    """
    # Load YAML configs
    config = load_config()
    strategies_config = load_strategies_config()

    # Load environment config
    env_config = load_env_config()

    # Validate configs
    validate_config(config)
    validate_env_config(env_config)

    # Combine into single config dict
    full_config = {
        "trading": config["trading"],
        "risk": config["risk"],
        "strategy": config["strategy"],
        "strategies": strategies_config,
        "backtesting": config.get("backtesting", {}),
        "logging": config.get("logging", {}),
        "env": env_config,
    }

    return full_config


# Usage example:
"""
from src.utils.config_loader import get_full_config

config = get_full_config()

# Access config values
trading_pairs = config["trading"]["pairs"]
max_position_size = config["risk"]["max_position_size_pct"]
api_key = config["env"]["kraken_api_key"]
is_paper_trading = config["env"]["paper_trading"]

# Access strategy-specific config
rsi_period = config["strategies"]["technical"]["indicators"]["rsi"]["period"]
"""
