resource "aws_dynamodb_table" "users" {
  name         = "${var.project_name}-users"
  billing_mode = "PAY_PER_REQUEST"
  hash_key     = "userId"

  attribute {
    name = "userId"
    type = "S"
  }

  server_side_encryption {
    enabled = true
  }
}

resource "aws_dynamodb_table" "jobs" {
  name         = "${var.project_name}-jobs"
  billing_mode = "PAY_PER_REQUEST"
  hash_key     = "jobId"

  attribute {
    name = "jobId"
    type = "S"
  }

  attribute {
    name = "status"
    type = "S"
  }

  attribute {
    name = "postedAt"
    type = "N"
  }

  global_secondary_index {
    name            = "openJobs"
    projection_type = "ALL"

    key_schema {
      attribute_name = "status"
      key_type       = "HASH"
    }

    key_schema {
      attribute_name = "postedAt"
      key_type       = "RANGE"
    }
  }

  stream_enabled   = true
  stream_view_type = "NEW_AND_OLD_IMAGES"

  server_side_encryption {
    enabled = true
  }
}

resource "aws_dynamodb_table" "applications" {
  name         = "${var.project_name}-applications"
  billing_mode = "PAY_PER_REQUEST"
  hash_key     = "userId"
  range_key    = "jobId"

  attribute {
    name = "userId"
    type = "S"
  }

  attribute {
    name = "jobId"
    type = "S"
  }

  attribute {
    name = "deadlineDay"
    type = "S"
  }

  global_secondary_index {
    name            = "byDeadline"
    projection_type = "ALL"

    key_schema {
      attribute_name = "deadlineDay"
      key_type       = "HASH"
    }
  }

  server_side_encryption {
    enabled = true
  }
}

resource "aws_dynamodb_table" "saved_searches" {
  name         = "${var.project_name}-saved-searches"
  billing_mode = "PAY_PER_REQUEST"
  hash_key     = "userId"
  range_key    = "searchId"

  attribute {
    name = "userId"
    type = "S"
  }

  attribute {
    name = "searchId"
    type = "S"
  }

  attribute {
    name = "frequency"
    type = "S"
  }

  attribute {
    name = "nextRunAt"
    type = "N"
  }

  global_secondary_index {
    name            = "dueSearches"
    projection_type = "ALL"

    key_schema {
      attribute_name = "frequency"
      key_type       = "HASH"
    }

    key_schema {
      attribute_name = "nextRunAt"
      key_type       = "RANGE"
    }
  }

  server_side_encryption {
    enabled = true
  }
}

resource "aws_dynamodb_table" "agent_runs" {
  name         = "${var.project_name}-agent-runs"
  billing_mode = "PAY_PER_REQUEST"
  hash_key     = "userId"
  range_key    = "runId"

  attribute {
    name = "userId"
    type = "S"
  }

  attribute {
    name = "runId"
    type = "S"
  }

  ttl {
    attribute_name = "expiresAt"
    enabled        = true
  }

  server_side_encryption {
    enabled = true
  }
}

resource "aws_dynamodb_table" "outbox" {
  name         = "${var.project_name}-outbox"
  billing_mode = "PAY_PER_REQUEST"
  hash_key     = "idempotencyKey"

  attribute {
    name = "idempotencyKey"
    type = "S"
  }

  attribute {
    name = "queue"
    type = "S"
  }

  attribute {
    name = "nextAttemptAt"
    type = "N"
  }

  global_secondary_index {
    name            = "pending"
    projection_type = "ALL"

    key_schema {
      attribute_name = "queue"
      key_type       = "HASH"
    }

    key_schema {
      attribute_name = "nextAttemptAt"
      key_type       = "RANGE"
    }
  }

  ttl {
    attribute_name = "expiresAt"
    enabled        = true
  }

  server_side_encryption {
    enabled = true
  }
}
