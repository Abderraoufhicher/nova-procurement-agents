from uagents import Model


class AccountingAuditTask(Model):
    """Verified, read-only NOVA findings sent to one specialist accounting agent."""
    request_id: str
    company_id: str
    agent_key: str
    language: str
    evidence_json: str
    auth_signature: str


class AccountingAuditAssessment(Model):
    request_id: str
    agent_key: str
    status: str
    summary: str
    assessment_json: str = "{}"
    caveats_json: str = "[]"
