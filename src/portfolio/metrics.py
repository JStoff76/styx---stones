"""
Performance Metrics

Calculates trading performance metrics including Sharpe ratio,
maximum drawdown, win rate, and other key statistics.
"""

from typing import List, Dict
import numpy as np
from datetime import datetime
from loguru import logger


class PerformanceMetrics:
    """
    Calculates performance metrics for trading strategies.
    """

    @staticmethod
    def calculate_returns(portfolio_values: List[float]) -> np.ndarray:
        """
        Calculate returns from portfolio values.

        Args:
            portfolio_values: List of portfolio values over time

        Returns:
            Array of returns
        """
        if len(portfolio_values) < 2:
            return np.array([])

        values = np.array(portfolio_values)
        returns = np.diff(values) / values[:-1]

        return returns

    @staticmethod
    def sharpe_ratio(
        portfolio_values: List[float], risk_free_rate: float = 0.0, periods_per_year: int = 252
    ) -> float:
        """
        Calculate Sharpe ratio.

        Sharpe Ratio = (Mean Return - Risk Free Rate) / Std Dev of Returns

        Args:
            portfolio_values: List of portfolio values
            risk_free_rate: Annual risk-free rate (default 0.0)
            periods_per_year: Number of trading periods per year (252 for daily)

        Returns:
            Sharpe ratio
        """
        returns = PerformanceMetrics.calculate_returns(portfolio_values)

        if len(returns) == 0:
            return 0.0

        mean_return = np.mean(returns)
        std_return = np.std(returns)

        if std_return == 0:
            return 0.0

        # Annualize
        annual_return = mean_return * periods_per_year
        annual_std = std_return * np.sqrt(periods_per_year)

        sharpe = (annual_return - risk_free_rate) / annual_std

        logger.debug(f"Sharpe ratio: {sharpe:.2f}")
        return sharpe

    @staticmethod
    def sortino_ratio(
        portfolio_values: List[float], risk_free_rate: float = 0.0, periods_per_year: int = 252
    ) -> float:
        """
        Calculate Sortino ratio (like Sharpe but only considers downside volatility).

        Args:
            portfolio_values: List of portfolio values
            risk_free_rate: Annual risk-free rate
            periods_per_year: Number of trading periods per year

        Returns:
            Sortino ratio
        """
        returns = PerformanceMetrics.calculate_returns(portfolio_values)

        if len(returns) == 0:
            return 0.0

        mean_return = np.mean(returns)

        # Only consider negative returns for downside deviation
        downside_returns = returns[returns < 0]

        if len(downside_returns) == 0:
            return 0.0

        downside_std = np.std(downside_returns)

        if downside_std == 0:
            return 0.0

        # Annualize
        annual_return = mean_return * periods_per_year
        annual_downside_std = downside_std * np.sqrt(periods_per_year)

        sortino = (annual_return - risk_free_rate) / annual_downside_std

        logger.debug(f"Sortino ratio: {sortino:.2f}")
        return sortino

    @staticmethod
    def max_drawdown(portfolio_values: List[float]) -> Dict:
        """
        Calculate maximum drawdown.

        Args:
            portfolio_values: List of portfolio values

        Returns:
            Dictionary with max_drawdown, max_drawdown_pct, peak_value, trough_value
        """
        if len(portfolio_values) < 2:
            return {
                "max_drawdown": 0.0,
                "max_drawdown_pct": 0.0,
                "peak_value": 0.0,
                "trough_value": 0.0,
            }

        values = np.array(portfolio_values)
        running_max = np.maximum.accumulate(values)
        drawdown = running_max - values
        max_dd = np.max(drawdown)
        max_dd_idx = np.argmax(drawdown)

        peak_value = running_max[max_dd_idx]
        trough_value = values[max_dd_idx]
        max_dd_pct = (max_dd / peak_value * 100) if peak_value > 0 else 0.0

        result = {
            "max_drawdown": max_dd,
            "max_drawdown_pct": max_dd_pct,
            "peak_value": peak_value,
            "trough_value": trough_value,
        }

        logger.debug(f"Max drawdown: ${max_dd:.2f} ({max_dd_pct:.2f}%)")
        return result

    @staticmethod
    def calmar_ratio(portfolio_values: List[float], periods_per_year: int = 252) -> float:
        """
        Calculate Calmar ratio (annual return / max drawdown).

        Args:
            portfolio_values: List of portfolio values
            periods_per_year: Number of trading periods per year

        Returns:
            Calmar ratio
        """
        if len(portfolio_values) < 2:
            return 0.0

        # Calculate annualized return
        total_return = (portfolio_values[-1] - portfolio_values[0]) / portfolio_values[0]
        num_periods = len(portfolio_values)
        annualized_return = (1 + total_return) ** (periods_per_year / num_periods) - 1

        # Calculate max drawdown
        dd_metrics = PerformanceMetrics.max_drawdown(portfolio_values)
        max_dd_pct = dd_metrics["max_drawdown_pct"] / 100

        if max_dd_pct == 0:
            return 0.0

        calmar = annualized_return / max_dd_pct

        logger.debug(f"Calmar ratio: {calmar:.2f}")
        return calmar

    @staticmethod
    def win_rate(trades: List[Dict]) -> float:
        """
        Calculate win rate from trade history.

        Args:
            trades: List of trade dictionaries with 'pnl' field

        Returns:
            Win rate (0.0 to 1.0)
        """
        if len(trades) == 0:
            return 0.0

        winning_trades = sum(1 for trade in trades if trade.get("pnl", 0) > 0)
        win_rate = winning_trades / len(trades)

        logger.debug(f"Win rate: {win_rate * 100:.2f}%")
        return win_rate

    @staticmethod
    def profit_factor(trades: List[Dict]) -> float:
        """
        Calculate profit factor (total wins / total losses).

        Args:
            trades: List of trade dictionaries with 'pnl' field

        Returns:
            Profit factor
        """
        total_wins = sum(trade.get("pnl", 0) for trade in trades if trade.get("pnl", 0) > 0)
        total_losses = abs(
            sum(trade.get("pnl", 0) for trade in trades if trade.get("pnl", 0) < 0)
        )

        if total_losses == 0:
            return float("inf") if total_wins > 0 else 0.0

        profit_factor = total_wins / total_losses

        logger.debug(f"Profit factor: {profit_factor:.2f}")
        return profit_factor

    @staticmethod
    def average_trade_pnl(trades: List[Dict]) -> Dict:
        """
        Calculate average P&L statistics.

        Args:
            trades: List of trade dictionaries with 'pnl' field

        Returns:
            Dictionary with avg_win, avg_loss, avg_trade
        """
        if len(trades) == 0:
            return {"avg_win": 0.0, "avg_loss": 0.0, "avg_trade": 0.0}

        winning_trades = [trade["pnl"] for trade in trades if trade.get("pnl", 0) > 0]
        losing_trades = [trade["pnl"] for trade in trades if trade.get("pnl", 0) < 0]

        avg_win = np.mean(winning_trades) if winning_trades else 0.0
        avg_loss = np.mean(losing_trades) if losing_trades else 0.0
        avg_trade = np.mean([trade.get("pnl", 0) for trade in trades])

        return {"avg_win": avg_win, "avg_loss": avg_loss, "avg_trade": avg_trade}

    @staticmethod
    def calculate_all_metrics(
        portfolio_values: List[float],
        trades: List[Dict],
        risk_free_rate: float = 0.0,
        periods_per_year: int = 252,
    ) -> Dict:
        """
        Calculate all performance metrics.

        Args:
            portfolio_values: List of portfolio values over time
            trades: List of trade dictionaries
            risk_free_rate: Annual risk-free rate
            periods_per_year: Trading periods per year

        Returns:
            Dictionary with all metrics
        """
        if len(portfolio_values) < 2:
            return {}

        initial_value = portfolio_values[0]
        final_value = portfolio_values[-1]
        total_return = (final_value - initial_value) / initial_value
        total_return_pct = total_return * 100

        # Annualized return
        num_periods = len(portfolio_values)
        annualized_return = (1 + total_return) ** (periods_per_year / num_periods) - 1
        annualized_return_pct = annualized_return * 100

        # Risk metrics
        sharpe = PerformanceMetrics.sharpe_ratio(
            portfolio_values, risk_free_rate, periods_per_year
        )
        sortino = PerformanceMetrics.sortino_ratio(
            portfolio_values, risk_free_rate, periods_per_year
        )
        calmar = PerformanceMetrics.calmar_ratio(portfolio_values, periods_per_year)

        # Drawdown metrics
        dd_metrics = PerformanceMetrics.max_drawdown(portfolio_values)

        # Trade metrics
        wr = PerformanceMetrics.win_rate(trades)
        pf = PerformanceMetrics.profit_factor(trades)
        avg_metrics = PerformanceMetrics.average_trade_pnl(trades)

        metrics = {
            "initial_value": initial_value,
            "final_value": final_value,
            "total_return": total_return,
            "total_return_pct": total_return_pct,
            "annualized_return": annualized_return,
            "annualized_return_pct": annualized_return_pct,
            "sharpe_ratio": sharpe,
            "sortino_ratio": sortino,
            "calmar_ratio": calmar,
            "max_drawdown": dd_metrics["max_drawdown"],
            "max_drawdown_pct": dd_metrics["max_drawdown_pct"],
            "total_trades": len(trades),
            "win_rate": wr,
            "win_rate_pct": wr * 100,
            "profit_factor": pf,
            "avg_win": avg_metrics["avg_win"],
            "avg_loss": avg_metrics["avg_loss"],
            "avg_trade": avg_metrics["avg_trade"],
        }

        return metrics


# Usage example:
"""
from src.portfolio.metrics import PerformanceMetrics

# Portfolio values over time
portfolio_values = [10000, 10200, 10150, 10400, 10350, 10600, 10550]

# Trade history
trades = [
    {'pnl': 200},
    {'pnl': -50},
    {'pnl': 250},
    {'pnl': -50},
    {'pnl': 250},
]

# Calculate all metrics
metrics = PerformanceMetrics.calculate_all_metrics(
    portfolio_values=portfolio_values,
    trades=trades,
    risk_free_rate=0.02  # 2% annual risk-free rate
)

print(f"Total Return: {metrics['total_return_pct']:.2f}%")
print(f"Sharpe Ratio: {metrics['sharpe_ratio']:.2f}")
print(f"Max Drawdown: {metrics['max_drawdown_pct']:.2f}%")
print(f"Win Rate: {metrics['win_rate_pct']:.2f}%")
print(f"Profit Factor: {metrics['profit_factor']:.2f}")
"""
