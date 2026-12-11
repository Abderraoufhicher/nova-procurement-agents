"""Typed Fetch.ai messages for NOVA accounting audit specialists."""
from uagents import Model


class AccountingAuditTask(Model):
    request_id: str
    company_id: str
    finding_id: str
    agent_key: str
    rule_code: str
    severity: str
    title: str
    description: str
    recommendation: str
    source_type: str
    source_id: str
    details_json: str = "{}"
    bridge_token: str


class AccountingAuditAssessment(Model):
    request_id: str
    finding_id: str
    agent_key: str
    status: str
    summary: str
    next_action: str
    confidence: float
    human_review_required: bool = True
