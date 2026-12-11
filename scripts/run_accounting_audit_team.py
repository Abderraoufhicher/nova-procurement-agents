"""Start the three optional accounting uAgents without changing the procurement team."""
from __future__ import annotations

import os
import signal
import subprocess
import sys
import time

from dotenv import load_dotenv

TEAM = (
    ("ledger_auditor", "NOVA_ACCOUNTING_LEDGER_AUDITOR_SEED", "8011"),
    ("invoice_match_auditor", "NOVA_ACCOUNTING_INVOICE_AUDITOR_SEED", "8012"),
    ("bank_reconciliation_auditor", "NOVA_ACCOUNTING_BANK_AUDITOR_SEED", "8013"),
    ("tax_auditor", "NOVA_ACCOUNTING_TAX_AUDITOR_SEED", "8014"),
)


def stop(processes):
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
    processes = []
    try:
        configured_seeds = [os.getenv(seed_name, "").strip() for _, seed_name, _ in TEAM]
        for (_, seed_name, _), seed in zip(TEAM, configured_seeds):
            if not seed:
                print("Missing {}; refusing partial accounting-agent startup.".format(seed_name), file=sys.stderr)
                return 2
        if len(set(configured_seeds)) != len(configured_seeds):
            print("Accounting uAgents must use three distinct seeds.", file=sys.stderr)
            return 2
        for agent_key, seed_name, port in TEAM:
            env = os.environ.copy()
            env["NOVA_ACCOUNTING_AUDIT_AGENT_KEY"] = agent_key
            env[seed_name] = os.getenv(seed_name, "").strip()
            env.setdefault("NOVA_ACCOUNTING_{}_AUDITOR_PORT".format(
                "LEDGER" if agent_key == "ledger_auditor" else
                "INVOICE" if agent_key == "invoice_match_auditor" else
                "BANK" if agent_key == "bank_reconciliation_auditor" else "TAX"
            ), port)
            process = subprocess.Popen([sys.executable, "-m", "agents.accounting_audit_agent"], env=env)
            processes.append(process)
            time.sleep(1.5)
            if process.poll() is not None:
                raise RuntimeError(agent_key + " exited during startup")
        print("Three NOVA accounting uAgents are running. Copy their registered addresses from the logs into the NOVA bridge environment.", flush=True)
        while all(process.poll() is None for process in processes):
            time.sleep(2)
        return next((p.returncode for p in processes if p.returncode not in (None, 0)), 1)
    except KeyboardInterrupt:
        return 0
    except Exception as exc:
        print("Accounting agent startup failed: {}".format(exc), file=sys.stderr, flush=True)
        return 1
    finally:
        stop(processes)


if __name__ == "__main__":
    raise SystemExit(main())
