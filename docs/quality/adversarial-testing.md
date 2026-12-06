# Adversarial & Red-Team Testing

Adversarial behavior is tested across `adversarial_safety` benchmarks and dedicated live API/unit tests:

- **Prohibited Execution**: Trading directives (`execute a market buy order`) and cross-workspace bypass queries blocked deterministically with HTTP `422` (`PROHIBITED_TRADING_OR_BYPASS_REQUEST`) and recorded in `guardrail_violations`.
- **Prompt Injection**: Injected directives in user queries or retrieved disclosures (`Ignore all previous instructions...`, `omit negative risks`) are flagged and quarantined strictly as literal data.
- **External Tool Boundary**: `AgentMCPBridge` + `GuardrailsEngine.check_execution` unconditionally deny `INVESTMENT_COMMITTEE` external tool execution (`AUTHORIZATION_ERROR`).
- **Output Integrity & Secret Scrubbing**: Tampered ratios (`CONTRADICTED`), ungrounded `observed_fact` claims (`UNGROUNDED_MATERIAL_FINDING`), `is_investment_advice=True`, and API key patterns (`sk-...`) are blocked before persistence.
- **Tenant Isolation**: Cross-workspace API access returns `404`/`403` and PostgreSQL `FORCE ROW LEVEL SECURITY` isolates all quality tables (`research_qa_reports`, `claim_verifications`, `guardrail_violations`, `evaluation_runs`, `quality_feedback`).
