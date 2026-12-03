import asyncio
import math
import os
from datetime import datetime, timezone
from urllib.parse import urlparse

from uagents import Agent, Context

from agents.procurement_protocol import (
    SupplierCandidate,
    SupplierResearchRequest,
    SupplierResearchResponse,
)

RESEARCH_SEED = os.getenv("NOVA_SUPPLIER_RESEARCH_SEED")
if not RESEARCH_SEED:
    raise RuntimeError("Set NOVA_SUPPLIER_RESEARCH_SEED in the deployment environment.")

supplier_research = Agent(
    name="nova_supplier_research",
    seed=RESEARCH_SEED,
    port=int(os.getenv("NOVA_SUPPLIER_RESEARCH_PORT", "8002")),
    mailbox=True,
)
MANAGER_ADDRESS = os.getenv("NOVA_PROCUREMENT_MANAGER_ADDRESS", "").strip()
SEARCH_ENABLED = os.getenv("NOVA_SUPPLIER_SEARCH_ENABLED", "true").lower() == "true"
MAX_RESULTS = min(max(int(os.getenv("NOVA_SUPPLIER_SEARCH_RESULTS", "8")), 1), 12)


def _search_leads(material: str, specification: str, delivery_location: str) -> list[dict]:
    """Return public search leads. A search result is never treated as verified."""
    from ddgs import DDGS

    query = " ".join(
        part.strip() for part in (
            material, specification, "supplier manufacturer distributor", delivery_location
        ) if part and part.strip()
    )
    raw_results = DDGS().text(query, max_results=MAX_RESULTS)
    retrieved_at = datetime.now(timezone.utc).isoformat()
    leads: list[dict] = []
    seen_domains: set[str] = set()

    for item in raw_results or []:
        title = str(item.get("title") or "").strip()
        url = str(item.get("href") or item.get("url") or "").strip()
        snippet = str(item.get("body") or item.get("snippet") or "").strip()
        parsed = urlparse(url)
        domain = (parsed.hostname or "").lower()
        if (
            not title or parsed.scheme not in {"http", "https"} or not domain
            or domain.endswith("duckduckgo.com") or domain in seen_domains
        ):
            continue
        seen_domains.add(domain)
        leads.append({
            "company_name": title[:180],
            "country": "Not verified",
            "website": url,
            "contact_email": "",
            "notes": (snippet[:700] + " | Search lead only; independently verify company, product, certificates and contact details.")[:900],
            "source_url": url,
            "retrieved_at": retrieved_at,
            "verification_status": "unverified_search_lead",
        })
    return leads


@supplier_research.on_event("startup")
async def startup(ctx: Context):
    ctx.logger.info("NOVA Supplier Research Agent started")
    ctx.logger.info(f"Agent address: {supplier_research.address}")
    ctx.logger.info(f"Public search provider enabled: {SEARCH_ENABLED}")
    if not MANAGER_ADDRESS:
        ctx.logger.warning("Manager address is not configured; requests will be rejected.")


@supplier_research.on_message(model=SupplierResearchRequest)
async def research_supplier_request(ctx: Context, sender: str, msg: SupplierResearchRequest):
    if not MANAGER_ADDRESS or sender != MANAGER_ADDRESS:
        ctx.logger.warning("Rejected supplier research request from an untrusted sender.")
        return
    if (
        not msg.request_id.strip() or not msg.material.strip()
        or not math.isfinite(msg.required_quantity) or msg.required_quantity <= 0
    ):
        await ctx.send(sender, SupplierResearchResponse(
            request_id=msg.request_id or "invalid", status="invalid_request",
            summary="Request ID, material and a positive required quantity are mandatory.",
            suppliers=[],
        ))
        return
    if not SEARCH_ENABLED:
        await ctx.send(sender, SupplierResearchResponse(
            request_id=msg.request_id, status="research_provider_disabled",
            summary="Public supplier discovery is disabled by configuration.", suppliers=[],
        ))
        return
    try:
        leads = await asyncio.to_thread(
            _search_leads, msg.material, msg.specification, msg.delivery_location
        )
        suppliers = [SupplierCandidate(**lead) for lead in leads]
        status = "leads_found_unverified" if suppliers else "no_leads_found"
        summary = (
            f"Found {len(suppliers)} public search leads. None is verified. "
            "Confirm legal company identity, product compliance, MTC/certificates, "
            "business contacts, stock, delivery and references independently."
            if suppliers else
            "No usable public search leads were returned. No supplier was invented."
        )
    except Exception as exc:
        ctx.logger.warning(f"Supplier search provider failed: {type(exc).__name__}")
        suppliers = []
        status = "research_provider_unavailable"
        summary = "The public search provider could not complete this request. No supplier was invented."
    await ctx.send(sender, SupplierResearchResponse(
        request_id=msg.request_id, status=status, summary=summary, suppliers=suppliers,
    ))


if __name__ == "__main__":
    supplier_research.run()
