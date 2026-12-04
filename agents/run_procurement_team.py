"""Start the NOVA six-agent procurement team and authenticated API bridge locally.

Run after loading private environment variables and validating them with scripts/check_env.py.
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


def main() -> int:
    load_dotenv()
    check = subprocess.run([sys.executable, 'scripts/check_env.py'], check=False)
    if check.returncode:
        return check.returncode
    env = os.environ.copy()
    processes: list[subprocess.Popen] = []
    try:
        for module in TEAM:
            process = subprocess.Popen([sys.executable, "-m", module], env=env)
            processes.append(process)
            time.sleep(1.5)
            if process.poll() is not None:
                raise RuntimeError("{} exited during startup".format(module))
        # Render injects PORT for the public web service; local runs keep port 8080.
        bridge_port = os.getenv("PORT", "8080")
        bridge = subprocess.Popen(
            [sys.executable, "-m", "uvicorn", "agents.api_bridge:app", "--host", "0.0.0.0", "--port", bridge_port],
            env=env,
        )
        processes.append(bridge)
        print("NOVA six-agent team and authenticated bridge are running. Press Ctrl+C to stop.")
        while all(process.poll() is None for process in processes):
            time.sleep(2)
        return next((p.returncode for p in processes if p.returncode not in (None, 0)), 1)
    except KeyboardInterrupt:
        return 0
    except Exception as exc:
        print("Team startup failed: {}".format(exc), file=sys.stderr)
        return 1
    finally:
        for process in reversed(processes):
            if process.poll() is None:
                process.send_signal(signal.SIGTERM)
        for process in processes:
            try:
                process.wait(timeout=10)
            except subprocess.TimeoutExpired:
                process.kill()


if __name__ == "__main__":
    raise SystemExit(main())
