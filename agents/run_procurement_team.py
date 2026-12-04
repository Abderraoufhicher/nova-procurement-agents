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
    ("agents.procurement_manager", "NOVA_PROCUREMENT_MANAGER_SEED"),
    ("agents.quotation_analysis", "NOVA_QUOTATION_ANALYSIS_SEED"),
    ("agents.negotiation_agent", "NOVA_NEGOTIATION_AGENT_SEED"),
    ("agents.purchase_order_agent", "NOVA_PURCHASE_ORDER_SEED"),
    ("agents.follow_up_agent", "NOVA_FOLLOW_UP_SEED"),
    ("agents.inventory_demand_agent", "NOVA_INVENTORY_DEMAND_SEED"),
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
                "NOVA bridge is available for health checks, but agent startup was blocked "
                "because the Procurement Manager identity or configured agent pairs are invalid. "
                "Add the required private values and redeploy.",
                flush=True,
            )
            while bridge.poll() is None:
                time.sleep(2)
            return bridge.returncode or 1

        started_agents = []
        skipped_agents = []
        for module, seed_variable in TEAM:
            address_variable = {
                "NOVA_PROCUREMENT_MANAGER_SEED": "NOVA_PROCUREMENT_MANAGER_ADDRESS",
                "NOVA_QUOTATION_ANALYSIS_SEED": "NOVA_QUOTATION_ANALYSIS_ADDRESS",
                "NOVA_NEGOTIATION_AGENT_SEED": "NOVA_NEGOTIATION_AGENT_ADDRESS",
                "NOVA_PURCHASE_ORDER_SEED": "NOVA_PURCHASE_ORDER_ADDRESS",
                "NOVA_FOLLOW_UP_SEED": "NOVA_FOLLOW_UP_AGENT_ADDRESS",
                "NOVA_INVENTORY_DEMAND_SEED": "NOVA_INVENTORY_DEMAND_AGENT_ADDRESS",
            }[seed_variable]
            # The manager's address is created by its own Agentverse registration
            # at startup; specialist agents still require both values in advance.
            manager_agent = seed_variable == "NOVA_PROCUREMENT_MANAGER_SEED"
            has_seed = bool(env.get(seed_variable, "").strip())
            has_address = bool(env.get(address_variable, "").strip())
            if not has_seed or (not manager_agent and not has_address):
                skipped_agents.append(module)
                requirement = seed_variable if manager_agent else "{} and {}".format(seed_variable, address_variable)
                print("Skipping {} until {} is configured.".format(module, requirement), flush=True)
                continue
            process = subprocess.Popen([sys.executable, "-m", module], env=env)
            processes.append(process)
            time.sleep(1.5)
            if process.poll() is not None:
                raise RuntimeError("{} exited during startup".format(module))
            started_agents.append(module)

        print(
            "NOVA staged agent deployment is running. Started: {}. Not configured yet: {}. "
            "The same six logical agents are being enabled incrementally; no duplicate team is created."
            .format(", ".join(started_agents), ", ".join(skipped_agents) or "none"),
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
