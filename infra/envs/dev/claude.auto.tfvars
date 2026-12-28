# How AWS identifies itself to Anthropic's API, from the Claude Console's
# Workload identity page (docs/runbook.md). IDs, not secrets. Without a rule,
# notes or voice memos are saved for you to fill in by hand.
claude = {
  organization_id    = "771a2be2-d47d-802c-8000-065b6923c662"
  service_account_id = "svac_014w5FhTxnTpkoATc8svdwwT"
  workspace_id       = "wrkspc_01UJZ6uugurYrpk43A3HVNoW"
  notes_rule_id      = "fdrl_01K38Y48wtnRqio7PecSej47" # role climbing-dev-api-lambda
  voice_rule_id      = "fdrl_01RDBEChSEUm9B8HfAXm2qV2" # role climbing-dev-extract-lambda
}
