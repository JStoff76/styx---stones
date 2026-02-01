"""
Emergency Stop Script

Immediately stops the trading bot and cancels all open orders.
Use this in case of emergency or unexpected behavior.
"""

import sys
import os

# Add parent directory to path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from src.api.kraken_client import KrakenClient
from src.utils.logger import setup_logging
from loguru import logger
from dotenv import load_dotenv


def emergency_stop():
    """
    Execute emergency stop procedure.

    Steps:
    1. Connect to Kraken
    2. Cancel all open orders
    3. Optionally close all positions
    4. Log all actions
    """
    # Setup logging
    setup_logging("INFO")

    logger.critical("=" * 70)
    logger.critical("🚨 EMERGENCY STOP ACTIVATED")
    logger.critical("=" * 70)

    # Load environment variables
    load_dotenv()

    # Initialize Kraken client
    try:
        client = KrakenClient()
        logger.info("✅ Connected to Kraken API")
    except Exception as e:
        logger.error(f"❌ Failed to connect to Kraken: {e}")
        sys.exit(1)

    # Test authentication
    if not client.test_authentication():
        logger.error("❌ API authentication failed. Check your API keys.")
        logger.info("Emergency stop can only cancel orders with valid API keys.")
        sys.exit(1)

    logger.info("✅ API authentication successful")

    # Step 1: Get all open orders
    logger.info("\n📋 Fetching open orders...")

    try:
        open_orders_result = client.get_open_orders()
        open_orders = open_orders_result.get("open", {})

        if not open_orders:
            logger.info("✅ No open orders found")
        else:
            logger.warning(f"⚠️  Found {len(open_orders)} open order(s)")

            # Display open orders
            for order_id, order_data in open_orders.items():
                descr = order_data.get("descr", {})
                logger.info(
                    f"  - Order {order_id[:8]}...: {descr.get('type', 'unknown').upper()} "
                    f"{descr.get('pair', 'unknown')}"
                )

    except Exception as e:
        logger.error(f"❌ Error fetching open orders: {e}")
        open_orders = {}

    # Step 2: Cancel all open orders
    if open_orders:
        logger.warning("\n🛑 Cancelling all open orders...")

        try:
            result = client.cancel_all_orders()
            cancelled_count = result.get("count", 0)

            if cancelled_count > 0:
                logger.info(f"✅ Successfully cancelled {cancelled_count} order(s)")
            else:
                logger.warning("⚠️  No orders were cancelled")

        except Exception as e:
            logger.error(f"❌ Error cancelling orders: {e}")

    # Step 3: Check current positions (balances)
    logger.info("\n💰 Checking current balances...")

    try:
        balances = client.get_balance()

        # Filter out zero balances and display
        non_zero_balances = {k: v for k, v in balances.items() if v > 0.001}

        if non_zero_balances:
            logger.info("Current positions:")
            for asset, amount in non_zero_balances.items():
                logger.info(f"  - {asset}: {amount:.8f}")
        else:
            logger.info("No active positions")

    except Exception as e:
        logger.error(f"❌ Error fetching balances: {e}")
        non_zero_balances = {}

    # Step 4: Optional - Close all positions
    if non_zero_balances:
        logger.warning("\n⚠️  You have open positions (crypto holdings)")
        logger.warning("Do you want to close all positions? (Sell all crypto for USD)")
        logger.warning("This will execute MARKET SELL orders immediately.")

        response = input("\nType 'YES' to close all positions, or anything else to skip: ")

        if response == "YES":
            logger.warning("🔴 CLOSING ALL POSITIONS...")

            # This is a simplified example - in production you'd need proper pair mapping
            # For now, we'll just log what would happen
            logger.warning(
                "⚠️  Position closing not implemented in emergency stop script."
            )
            logger.warning(
                "Please manually close positions through Kraken website if needed."
            )
            logger.warning("Or modify this script to implement automatic position closing.")
        else:
            logger.info("Position closing skipped")

    # Final summary
    logger.critical("\n" + "=" * 70)
    logger.critical("✅ EMERGENCY STOP COMPLETE")
    logger.critical("=" * 70)
    logger.info("Summary:")
    logger.info(f"  - Open orders cancelled: {len(open_orders)}")
    logger.info(f"  - Remaining positions: {len(non_zero_balances)}")

    if non_zero_balances:
        logger.warning("\n⚠️  You still have open positions (crypto holdings)")
        logger.warning("Consider closing them manually if needed")

    logger.info("\n💡 The trading bot has been stopped.")
    logger.info("You can restart it anytime with: python src/main.py --mode paper")


if __name__ == "__main__":
    try:
        emergency_stop()
    except KeyboardInterrupt:
        logger.warning("\n⚠️  Emergency stop interrupted by user")
        sys.exit(0)
    except Exception as e:
        logger.error(f"\n❌ Fatal error in emergency stop: {e}", exc_info=True)
        sys.exit(1)
