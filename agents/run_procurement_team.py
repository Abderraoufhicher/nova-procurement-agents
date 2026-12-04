"""Start the NOVA six-agent procurement team and authenticated API bridge.

The HTTP bridge starts first so Render can detect the assigned PORT even when
private agent credentials have not yet been configured. Agents start only after
the full environment validation succeeds.
"""
from __future__ import annotations

import os
import signal
import subprocess
import sys
import time

from dotenv import load_dotenv

TEAM = [
    "agents.quotation_analysis",
    "agents.negotiation_agent",
    "agents.purchase_order_agent",
    "agents.follow_up_agent",
    "agents.inventory_demand_agent",
    "agents.procurement_manager",
]


def stop_processes(processes: list[subprocess.Popen]) -> None:
    for process in reversed(processes):
        if process.poll() is None:
            process.send_signal(signal.SIGTERM)
    for process in processes:
        try:
            process.wait(timeout=10)
        except subprocess.TimeoutExpired:
            process.kill()


def main() -> int:
    load_dotenv()
    env = os.environ.copy()
    processes: list[subprocess.Popen] = []
    try:
        # Start the public HTTP bridge first; Render requires a listener on PORT.
        bridge_port = os.getenv("PORT", "8080")
        bridge = subprocess.Popen(
            [
                sys.executable, "-m", "uvicorn", "agents.api_bridge:app",
                "--host", "0.0.0.0", "--port", bridge_port,
            ],
            env=env,
        )
        processes.append(bridge)
        time.sleep(2)
        if bridge.poll() is not None:
            raise RuntimeError("The API bridge exited during startup")

        # Do not start agents with missing, placeholder, or invalid credentials.
        check = subprocess.run(
            [sys.executable, "scripts/check_env.py"],
            check=False,
            env=env,
        )
        if check.returncode:
            print(
                "NOVA bridge is available for health checks, but the six agents "
                "were NOT started because environment validation failed. "
                "Add the missing private variables and redeploy.",
                flush=True,
            )
            while bridge.poll() is None:
                time.sleep(2)
            return bridge.returncode or 1

        for module in TEAM:
            process = subprocess.Popen([sys.executable, "-m", module], env=env)
            processes.append(process)
            time.sleep(1.5)
            if process.poll() is not None:
                raise RuntimeError("{} exited during startup".format(module))

        print(
            "NOVA six-agent team and authenticated bridge are running. "
            "Press Ctrl+C to stop.",
            flush=True,
        )
        while all(process.poll() is None for process in processes):
            time.sleep(2)
        return next(
            (p.returncode for p in processes if p.returncode not in (None, 0)),
            1,
        )
    except KeyboardInterrupt:
        return 0
    except Exception as exc:
        print("Team startup failed: {}".format(exc), file=sys.stderr, flush=True)
        return 1
    finally:
        stop_processes(processes)


if __name__ == "__main__":
    raise SystemExit(main())
