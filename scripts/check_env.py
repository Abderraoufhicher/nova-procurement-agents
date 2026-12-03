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
