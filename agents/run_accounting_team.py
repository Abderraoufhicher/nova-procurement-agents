"""Launch the separate four-agent Fetch.ai accounting audit team."""
from __future__ import annotations

import os
import signal
import subprocess
import sys
import time

from dotenv import load_dotenv

TEAM = [
    ("agents.accounting_audit_manager", "NOVA_ACCOUNTING_AUDIT_MANAGER_SEED"),
    ("agents.ledger_auditor", "NOVA_LEDGER_AUDITOR_SEED"),
    ("agents.invoice_match_auditor", "NOVA_INVOICE_MATCH_AUDITOR_SEED"),
    ("agents.bank_reconciliation_auditor", "NOVA_BANK_RECONCILIATION_AUDITOR_SEED"),
]
ADDRESS_KEYS = [
    "NOVA_ACCOUNTING_AUDIT_MANAGER_ADDRESS",
    "NOVA_LEDGER_AUDITOR_ADDRESS",
    "NOVA_INVOICE_MATCH_AUDITOR_ADDRESS",
    "NOVA_BANK_RECONCILIATION_AUDITOR_ADDRESS",
]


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
    env = os.environ.copy()
    missing = [key for _, key in TEAM if not env.get(key, "").strip()]
    missing += [key for key in ADDRESS_KEYS if not env.get(key, "").strip()]
    if len(env.get("NOVA_ACCOUNTING_AGENT_SHARED_TOKEN", "").strip()) < 32:
        missing.append("NOVA_ACCOUNTING_AGENT_SHARED_TOKEN (minimum 32 characters)")
    if missing:
        print("Accounting agent startup blocked; missing private configuration: " + ", ".join(missing), flush=True)
        return 2

    processes = []
    try:
        for module, _ in TEAM:
            process = subprocess.Popen([sys.executable, "-m", module], env=env)
            processes.append(process)
            time.sleep(1.5)
            if process.poll() is not None:
                raise RuntimeError(module + " exited during startup")
        print("NOVA Fetch.ai accounting audit team started: manager + three specialists.", flush=True)
        while all(process.poll() is None for process in processes):
            time.sleep(2)
        return next((p.returncode for p in processes if p.returncode not in (None, 0)), 1)
    except KeyboardInterrupt:
        return 0
    except Exception as exc:
        print("Accounting agent startup failed: " + str(exc), file=sys.stderr, flush=True)
        return 1
    finally:
        stop(processes)


if __name__ == "__main__":
    raise SystemExit(main())
