"""Shared uAgents network selection for the complete NOVA agent roster."""
from __future__ import annotations

import os
from collections.abc import Mapping

SUPPORTED_AGENT_NETWORKS = frozenset({"testnet", "mainnet"})


def get_agent_network(environ: Mapping[str, str] | None = None) -> str:
    """Return one validated network for every agent; default safely to testnet."""
    source = os.environ if environ is None else environ
    network = source.get("NOVA_AGENT_NETWORK", "testnet").strip().lower()
    if network not in SUPPORTED_AGENT_NETWORKS:
        allowed = ", ".join(sorted(SUPPORTED_AGENT_NETWORKS))
        raise ValueError(f"NOVA_AGENT_NETWORK must be one of: {allowed}")
    return network


AGENT_NETWORK = get_agent_network()
