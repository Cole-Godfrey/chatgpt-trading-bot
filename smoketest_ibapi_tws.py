#!/usr/bin/env python3
"""Smoke test an Interactive Brokers TWS/Gateway API connection.

Prerequisites:
  - TWS or IB Gateway is running.
  - API access is enabled in TWS:
      Configure > API > Settings > Enable ActiveX and Socket Clients
  - The port matches the running session.
      TWS paper: 7497, TWS live: 7496, Gateway paper: 4002, Gateway live: 4001
"""

from __future__ import annotations

import argparse
import sys
import threading
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Optional

from ibapi.client import EClient
from ibapi.wrapper import EWrapper


@dataclass
class ConnectionState:
    next_order_id: Optional[int] = None
    current_time: Optional[int] = None
    accounts: str = ""
    errors: list[str] = field(default_factory=list)


class Controller(EWrapper, EClient):
    """Minimal IBAPI controller implementing both EWrapper and EClient."""

    def __init__(self) -> None:
        EWrapper.__init__(self)
        EClient.__init__(self, wrapper=self)
        self.state = ConnectionState()
        self.ready = threading.Event()
        self.current_time_received = threading.Event()
        self.connected_ack = threading.Event()

    def connectAck(self) -> None:
        self.connected_ack.set()
        print("Received connection acknowledgement from TWS.", flush=True)

    def nextValidId(self, orderId: int) -> None:
        self.state.next_order_id = orderId
        self.ready.set()
        print(f"Received next valid order id: {orderId}", flush=True)

    def currentTime(self, timestamp: int) -> None:
        self.state.current_time = timestamp
        self.current_time_received.set()
        readable_time = datetime.fromtimestamp(timestamp, tz=timezone.utc).isoformat()
        print(f"Received TWS current time: {readable_time}", flush=True)

    def managedAccounts(self, accountsList: str) -> None:
        self.state.accounts = accountsList
        print(f"Managed accounts: {accountsList}", flush=True)

    def error(
        self,
        reqId: int,
        errorCode: int,
        errorString: str,
        advancedOrderRejectJson: str = "",
    ) -> None:
        message = f"IB error reqId={reqId} code={errorCode}: {errorString}"
        if advancedOrderRejectJson:
            message = f"{message} advancedOrderRejectJson={advancedOrderRejectJson}"
        self.state.errors.append(message)
        print(message, file=sys.stderr)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Smoke test an Interactive Brokers TWS/Gateway API connection."
    )
    parser.add_argument("--host", default="127.0.0.1", help="TWS/Gateway host")
    parser.add_argument(
        "--port",
        type=int,
        default=7497,
        help="TWS/Gateway API port. Defaults to TWS paper trading port 7497.",
    )
    parser.add_argument(
        "--client-id",
        type=int,
        default=1,
        help="API client id. Use a unique id if other API clients are connected.",
    )
    parser.add_argument(
        "--timeout",
        type=float,
        default=10.0,
        help="Seconds to wait for each IBAPI callback.",
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    controller = Controller()

    print(
        f"Connecting to TWS/Gateway at {args.host}:{args.port} "
        f"with clientId={args.client_id}...",
        flush=True,
    )
    controller.connect(args.host, args.port, args.client_id)

    if not controller.isConnected():
        print("Failed to open socket connection to TWS/Gateway.", file=sys.stderr)
        return 1

    api_thread = threading.Thread(
        target=controller.run,
        name="ibapi-message-loop",
        daemon=True,
    )
    api_thread.start()

    try:
        if not controller.ready.wait(args.timeout):
            print(
                "Timed out waiting for nextValidId. Confirm TWS/Gateway is running, "
                "API socket clients are enabled, and the port is correct.",
                file=sys.stderr,
            )
            return 1

        controller.reqCurrentTime()
        if not controller.current_time_received.wait(args.timeout):
            print(
                "Timed out waiting for currentTime. The socket opened, but TWS/Gateway "
                "did not answer the smoke-test request.",
                file=sys.stderr,
            )
            return 1

        print("IBAPI smoke test passed: TWS/Gateway request/response is working.")
        return 0
    finally:
        controller.disconnect()
        api_thread.join(timeout=2.0)


if __name__ == "__main__":
    raise SystemExit(main())
