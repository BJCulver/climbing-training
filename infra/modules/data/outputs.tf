locals {
  tables = {
    users            = aws_dynamodb_table.users
    cycles           = aws_dynamodb_table.cycles
    block_templates  = aws_dynamodb_table.block_templates
    schedule_weeks   = aws_dynamodb_table.schedule_weeks
    sessions         = aws_dynamodb_table.sessions
    workout_entries  = aws_dynamodb_table.workout_entries
    test_checkpoints = aws_dynamodb_table.test_checkpoints
    test_results     = aws_dynamodb_table.test_results
  }
}

output "table_names" {
  description = "Logical name -> physical table name. Passed to Lambda as env vars."
  value       = { for k, t in local.tables : k => t.name }
}

output "table_arns" {
  description = "Table ARNs plus their index ARNs, for scoping Lambda IAM policies."
  value = flatten([
    for t in local.tables : [t.arn, "${t.arn}/index/*"]
  ])
}
