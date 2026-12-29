# 8 DynamoDB tables, all PAY_PER_REQUEST — $0 when idle. Key schemas
# are chosen per access pattern; see docs/data-model.md for which
# query each table/GSI exists to serve. Each can be restored to any moment
# in the last 35 days (docs/runbook.md).

resource "aws_dynamodb_table" "users" {
  name         = "${var.name_prefix}-users"
  billing_mode = "PAY_PER_REQUEST"
  hash_key     = "user_id"

  attribute {
    name = "user_id"
    type = "S"
  }
  attribute {
    name = "cognito_sub"
    type = "S"
  }

  global_secondary_index {
    name            = "cognito_sub-index"
    hash_key        = "cognito_sub"
    projection_type = "ALL"
  }

  point_in_time_recovery {
    enabled = true
  }
}

resource "aws_dynamodb_table" "cycles" {
  name         = "${var.name_prefix}-cycles"
  billing_mode = "PAY_PER_REQUEST"
  hash_key     = "user_id"
  range_key    = "cycle_id"

  attribute {
    name = "user_id"
    type = "S"
  }
  attribute {
    name = "cycle_id"
    type = "S"
  }

  point_in_time_recovery {
    enabled = true
  }
}

resource "aws_dynamodb_table" "block_templates" {
  name         = "${var.name_prefix}-block-templates"
  billing_mode = "PAY_PER_REQUEST"
  hash_key     = "user_id"
  range_key    = "template_id"

  attribute {
    name = "user_id"
    type = "S"
  }
  attribute {
    name = "template_id"
    type = "S"
  }

  point_in_time_recovery {
    enabled = true
  }
}

resource "aws_dynamodb_table" "schedule_weeks" {
  name         = "${var.name_prefix}-schedule-weeks"
  billing_mode = "PAY_PER_REQUEST"
  hash_key     = "user_id"
  range_key    = "week_start_date"

  attribute {
    name = "user_id"
    type = "S"
  }
  attribute {
    name = "week_start_date"
    type = "S"
  }

  point_in_time_recovery {
    enabled = true
  }
}

# Keyed by session_id, not user_id: the AI pipeline recovers a bare
# session_id from the Transcribe job name and needs a point lookup.
resource "aws_dynamodb_table" "sessions" {
  name         = "${var.name_prefix}-sessions"
  billing_mode = "PAY_PER_REQUEST"
  hash_key     = "session_id"

  attribute {
    name = "session_id"
    type = "S"
  }
  attribute {
    name = "user_id"
    type = "S"
  }
  attribute {
    name = "date_sk"
    type = "S"
  }

  global_secondary_index {
    name            = "user_date-index"
    hash_key        = "user_id"
    range_key       = "date_sk"
    projection_type = "ALL"
  }

  point_in_time_recovery {
    enabled = true
  }
}

resource "aws_dynamodb_table" "workout_entries" {
  name         = "${var.name_prefix}-workout-entries"
  billing_mode = "PAY_PER_REQUEST"
  hash_key     = "user_id"
  range_key    = "date_sk"

  attribute {
    name = "user_id"
    type = "S"
  }
  attribute {
    name = "date_sk"
    type = "S"
  }
  attribute {
    name = "exercise_sk"
    type = "S"
  }

  global_secondary_index {
    name            = "exercise-index"
    hash_key        = "user_id"
    range_key       = "exercise_sk"
    projection_type = "ALL"
  }

  point_in_time_recovery {
    enabled = true
  }
}

resource "aws_dynamodb_table" "test_checkpoints" {
  name         = "${var.name_prefix}-test-checkpoints"
  billing_mode = "PAY_PER_REQUEST"
  hash_key     = "user_id"
  range_key    = "checkpoint_sk"

  attribute {
    name = "user_id"
    type = "S"
  }
  attribute {
    name = "checkpoint_sk"
    type = "S"
  }

  point_in_time_recovery {
    enabled = true
  }
}

resource "aws_dynamodb_table" "test_results" {
  name         = "${var.name_prefix}-test-results"
  billing_mode = "PAY_PER_REQUEST"
  hash_key     = "user_id"
  range_key    = "result_sk"

  attribute {
    name = "user_id"
    type = "S"
  }
  attribute {
    name = "result_sk"
    type = "S"
  }

  point_in_time_recovery {
    enabled = true
  }
}
