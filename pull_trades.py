"""
Pull trade history from Interactive Brokers TWS via ib_insync.

Usage:
    pip install -r requirements.txt
    python pull_trades.py [--days 30] [--output trades.csv]

Connects to TWS on localhost:7497 (live account) in READ-ONLY mode.
"""

import argparse
import sys
from datetime import datetime, timedelta
from pathlib import Path

from ib_insync import IB, FlexReport


def connect(host: str = "127.0.0.1", port: int = 7497, client_id: int = 10) -> IB:
    """Connect to TWS in read-only mode."""
    ib = IB()
    ib.connect(host, port, clientId=client_id, readonly=True)
    print(f"Connected to TWS — account: {ib.managedAccounts()}")
    return ib


def pull_executions(ib: IB, days: int = 30) -> list[dict]:
    """Pull execution (fill) records for the last N days.

    TWS limits execution history to ~7 days via the API. For longer
    history, use Flex Queries through the IB web portal.
    """
    # Request executions — TWS returns up to ~7 days regardless of filter
    fills = ib.fills()

    records = []
    for fill in fills:
        contract = fill.contract
        execution = fill.execution
        commission = fill.commissionReport

        records.append({
            "time": execution.time,
            "symbol": contract.symbol,
            "secType": contract.secType,
            "exchange": execution.exchange,
            "side": execution.side,
            "quantity": execution.shares,
            "price": execution.price,
            "avgPrice": execution.avgPrice,
            "orderId": execution.orderId,
            "execId": execution.execId,
            "commission": commission.commission if commission else None,
            "realizedPNL": commission.realizedPNL if commission else None,
            "currency": contract.currency,
            "account": execution.acctNumber,
        })

    print(f"Retrieved {len(records)} execution(s) from TWS.")
    return records


def pull_trades(ib: IB) -> list[dict]:
    """Pull open and completed trades from the current TWS session."""
    trades = ib.trades()

    records = []
    for trade in trades:
        contract = trade.contract
        order = trade.order
        status = trade.orderStatus

        records.append({
            "symbol": contract.symbol,
            "secType": contract.secType,
            "action": order.action,
            "totalQuantity": order.totalQuantity,
            "orderType": order.orderType,
            "limitPrice": order.lmtPrice,
            "status": status.status,
            "filled": status.filled,
            "avgFillPrice": status.avgFillPrice,
            "remaining": status.remaining,
            "currency": contract.currency,
        })

    print(f"Retrieved {len(records)} trade(s) from TWS session.")
    return records


def save_csv(records: list[dict], output_path: str) -> None:
    """Save records to CSV using pandas."""
    import pandas as pd

    if not records:
        print("No records to save.")
        return

    df = pd.DataFrame(records)
    Path(output_path).parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(output_path, index=False)
    print(f"Saved {len(records)} records to {output_path}")


def main():
    parser = argparse.ArgumentParser(description="Pull trade history from IB TWS")
    parser.add_argument("--host", default="127.0.0.1", help="TWS host (default: 127.0.0.1)")
    parser.add_argument("--port", type=int, default=7497, help="TWS port (default: 7497)")
    parser.add_argument("--client-id", type=int, default=10, help="API client ID (default: 10)")
    parser.add_argument("--output", default="output/trades.csv", help="Output CSV path")
    parser.add_argument(
        "--type",
        choices=["executions", "trades", "both"],
        default="both",
        help="What to pull: executions (fills), trades (orders), or both",
    )
    args = parser.parse_args()

    ib = None
    try:
        ib = connect(args.host, args.port, args.client_id)

        all_records = []

        if args.type in ("executions", "both"):
            executions = pull_executions(ib)
            if executions:
                save_csv(executions, args.output.replace(".csv", "_executions.csv"))
                all_records.extend(executions)

        if args.type in ("trades", "both"):
            trades = pull_trades(ib)
            if trades:
                save_csv(trades, args.output.replace(".csv", "_orders.csv"))
                all_records.extend(trades)

        if not all_records:
            print("No trade data found. Note: TWS API only returns ~7 days of history.")
            print("For longer history, set up a Flex Query at https://www.interactivebrokers.com")

    except ConnectionRefusedError:
        print("ERROR: Could not connect to TWS.", file=sys.stderr)
        print("Make sure TWS/IB Gateway is running and API connections are enabled.", file=sys.stderr)
        print(f"  Host: {args.host}  Port: {args.port}", file=sys.stderr)
        sys.exit(1)
    except Exception as e:
        print(f"ERROR: {e}", file=sys.stderr)
        sys.exit(1)
    finally:
        if ib and ib.isConnected():
            ib.disconnect()
            print("Disconnected from TWS.")


if __name__ == "__main__":
    main()
