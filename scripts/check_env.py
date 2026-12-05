"""Fail-fast validation for NOVA's Codespaces environment.

This script reports variable names and never prints secret values.
"""
from __future__ import annotations

import os
import sys

from dotenv import load_dotenv

SEED_VARIABLES = [
    "NOVA_PROCUREMENT_MANAGER_SEED",
    "NOVA_QUOTATION_ANALYSIS_SEED",
    "NOVA_NEGOTIATION_AGENT_SEED",
    "NOVA_PURCHASE_ORDER_SEED",
    "NOVA_FOLLOW_UP_SEED",
    "NOVA_INVENTORY_DEMAND_SEED",
]
ADDRESS_VARIABLES = [
    "NOVA_PROCUREMENT_MANAGER_ADDRESS",
    "NOVA_QUOTATION_ANALYSIS_ADDRESS",
    "NOVA_NEGOTIATION_AGENT_ADDRESS",
    "NOVA_PURCHASE_ORDER_ADDRESS",
    "NOVA_FOLLOW_UP_AGENT_ADDRESS",
    "NOVA_INVENTORY_DEMAND_AGENT_ADDRESS",
]
PLACEHOLDER_PREFIXES = ("replace-", "agent1replace", "your_", "change-me")


def validate_environment(environ: dict[str, str]) -> list[str]:
    errors: list[str] = []
    partial_mode = environ.get("NOVA_ALLOW_PARTIAL_AGENT_START", "true").strip().lower() not in ("0", "false", "no")

    if partial_mode:
        # Start the existing manager as soon as its identity is ready.
        # Specialist agents can be added incrementally without creating duplicates.
        manager_seed = environ.get("NOVA_PROCUREMENT_MANAGER_SEED", "").strip()
        manager_address = environ.get("NOVA_PROCUREMENT_MANAGER_ADDRESS", "").strip()
        if not manager_seed or manager_seed.lower().startswith(PLACEHOLDER_PREFIXES):
            errors.append("NOVA_PROCUREMENT_MANAGER_SEED is missing or still a placeholder")
        # The manager must be allowed to start before its address exists:
        # its Agentverse registration produces the address needed by NOVA.
        if manager_address and (not manager_address.startswith("agent1") or manager_address.lower().startswith("agent1replace")):
            errors.append("NOVA_PROCUREMENT_MANAGER_ADDRESS must contain a registered Procurement Manager address when provided")

        configured_seeds = []
        for seed_name, address_name in zip(SEED_VARIABLES[1:], ADDRESS_VARIABLES[1:]):
            seed = environ.get(seed_name, "").strip()
            address = environ.get(address_name, "").strip()
            # An agent still being created is simply left inactive until both
            # its seed and its registered address are present.
            if seed and seed.lower().startswith(PLACEHOLDER_PREFIXES):
                errors.append(f"{seed_name} is still a placeholder")
            if address and (not address.startswith("agent1") or address.lower().startswith("agent1replace")):
                errors.append(f"{address_name} must contain a registered Agentverse agent address")
            if seed:
                configured_seeds.append(seed)

        all_seeds = ([manager_seed] if manager_seed else []) + configured_seeds
        if len(all_seeds) != len(set(all_seeds)):
            errors.append("Configured agent seeds must be unique; do not reuse a seed between agents")
        return errors
    for name in SEED_VARIABLES + ["NOVA_SMOKE_TEST_SEED"]:
        value = environ.get(name, "").strip()
        if not value or value.lower().startswith(PLACEHOLDER_PREFIXES):
            errors.append(f"{name} is missing or still a placeholder")
    seeds = [environ.get(name, "").strip() for name in SEED_VARIABLES]
    if len([seed for seed in seeds if seed]) != len(set(seed for seed in seeds if seed)):
        errors.append("Agent seeds must be unique; do not reuse a seed between agents")

    for name in ADDRESS_VARIABLES:
        value = environ.get(name, "").strip()
        if not value.startswith("agent1") or value.lower().startswith("agent1replace"):
            errors.append(f"{name} must contain a registered Agentverse agent address")

    api_url = environ.get("NOVA_API_URL", "https://nova-api-xpv0.onrender.com").strip()
    if not api_url.startswith("https://"):
        errors.append("NOVA_API_URL must use HTTPS")
    api_token = environ.get("NOVA_API_TOKEN", "").strip()
    if len(api_token.split(".")) != 3 or api_token.lower().startswith(PLACEHOLDER_PREFIXES):
        errors.append("NOVA_API_TOKEN must be a private JWT access token issued by NOVA Platform")

    token = environ.get("NOVA_BRIDGE_API_TOKEN", "").strip()
    if len(token) < 32 or token.lower().startswith(PLACEHOLDER_PREFIXES):
        errors.append("NOVA_BRIDGE_API_TOKEN must be a private random value of at least 32 characters")
    session_secret = environ.get("NOVA_ACCOUNTS_SESSION_SECRET", "").strip()
    if len(session_secret) < 32 or session_secret.lower().startswith(PLACEHOLDER_PREFIXES):
        errors.append("NOVA_ACCOUNTS_SESSION_SECRET must be a private random value of at least 32 characters")
    bootstrap_key = environ.get("NOVA_ACCOUNTS_BOOTSTRAP_KEY", "").strip()
    if len(bootstrap_key) < 24 or bootstrap_key.lower().startswith(PLACEHOLDER_PREFIXES):
        errors.append("NOVA_ACCOUNTS_BOOTSTRAP_KEY must be a private random value of at least 24 characters")
    return errors


if __name__ == "__main__":
    load_dotenv()
    problems = validate_environment(dict(os.environ))
    if problems:
        print("NOVA configuration is incomplete:")
        for problem in problems:
            print(f"- {problem}")
        sys.exit(1)
    print("NOVA environment configuration passed. Secret values were not displayed.")
    asi_configured = bool(
        os.environ.get("ASI_ONE_API_KEY", "").strip()
        or os.environ.get("ASI1_API_KEY", "").strip()
    )
    bridge_configured = (
        len(os.environ.get("NOVA_BRIDGE_API_TOKEN", "").strip()) >= 32
        and os.environ.get("NOVA_PROCUREMENT_MANAGER_ADDRESS", "").strip().startswith("agent1")
    )
    print("ASI:One model credential: {}.".format("configured" if asi_configured else "not configured"))
    print("Private Copilot bridge authentication: {}.".format("configured" if bridge_configured else "not configured"))
