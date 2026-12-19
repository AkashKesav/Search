resource "aws_cloudwatch_log_group" "worker" {
  name              = local.worker_log_group_name
  retention_in_days = 30
}

resource "aws_iam_role" "worker" {
  name               = "${var.project_name}-worker-role"
  assume_role_policy = data.aws_iam_policy_document.lambda_assume.json
}

resource "aws_iam_role_policy_attachment" "worker_basic" {
  role       = aws_iam_role.worker.name
  policy_arn = "arn:aws:iam::aws:policy/service-role/AWSLambdaBasicExecutionRole"
}

data "aws_iam_policy_document" "worker" {
  statement {
    sid    = "DynamoTables"
    effect = "Allow"
    actions = [
      "dynamodb:GetItem",
      "dynamodb:PutItem",
      "dynamodb:UpdateItem",
      "dynamodb:DeleteItem",
      "dynamodb:Query",
      "dynamodb:Scan",
      "dynamodb:BatchGetItem",
      "dynamodb:BatchWriteItem",
      "dynamodb:DescribeTable",
    ]
    resources = concat(local.table_arns, [for arn in local.table_arns : "${arn}/index/*"])
  }

  statement {
    sid    = "JobsStream"
    effect = "Allow"
    actions = [
      "dynamodb:DescribeStream",
      "dynamodb:GetRecords",
      "dynamodb:GetShardIterator",
      "dynamodb:ListStreams",
    ]
    resources = [aws_dynamodb_table.jobs.stream_arn, "${aws_dynamodb_table.jobs.stream_arn}/*"]
  }

  statement {
    sid    = "KnowledgeBaseIngest"
    effect = "Allow"
    actions = [
      "bedrock:IngestKnowledgeBaseDocuments",
      "bedrock:DeleteKnowledgeBaseDocuments",
      "bedrock:StartIngestionJob",
      "bedrock:GetIngestionJob",
      "bedrock:GetKnowledgeBase",
      "bedrock:GetDataSource",
      "bedrock:Retrieve",
    ]
    resources = [aws_bedrockagent_knowledge_base.jobs.arn, "${aws_bedrockagent_knowledge_base.jobs.arn}/*"]
  }

  statement {
    sid    = "ModelInvoke"
    effect = "Allow"
    actions = [
      "bedrock:InvokeModel",
      "bedrock:InvokeModelWithResponseStream",
      "bedrock:Converse",
      "bedrock:ConverseStream",
      "bedrock:ApplyGuardrail",
    ]
    resources = [
      "arn:aws:bedrock:${var.aws_region}:${local.account_id}:inference-profile/${var.bedrock_model_id}",
      "arn:aws:bedrock:*::foundation-model/*",
      aws_bedrock_guardrail.agent.guardrail_arn,
      "${aws_bedrock_guardrail.agent.guardrail_arn}/*",
    ]
  }

  statement {
    sid       = "SendEmail"
    effect    = "Allow"
    actions   = ["ses:SendEmail", "ses:SendRawEmail"]
    resources = [aws_sesv2_email_identity.sender.arn, aws_sesv2_configuration_set.email.arn]
  }

  statement {
    sid       = "ReadParameters"
    effect    = "Allow"
    actions   = ["ssm:GetParameter", "ssm:GetParameters"]
    resources = local.ssm_parameter_arns
  }
}

resource "aws_iam_role_policy" "worker" {
  name   = "${var.project_name}-worker-policy"
  role   = aws_iam_role.worker.id
  policy = data.aws_iam_policy_document.worker.json
}

resource "aws_lambda_function" "worker" {
  function_name = local.worker_function_name
  role          = aws_iam_role.worker.arn
  package_type  = "Image"
  image_uri     = local.backend_image_uri
  architectures = ["arm64"]
  memory_size   = 512
  timeout       = 300

  image_config {
    command = ["app.worker.handler"]
  }

  environment {
    variables = {
      PROJECT_NAME              = var.project_name
      SSM_PREFIX                = local.ssm_prefix
      STORE_MODE                = "dynamodb"
      USERS_TABLE               = local.table_names.users
      JOBS_TABLE                = local.table_names.jobs
      APPLICATIONS_TABLE        = local.table_names.applications
      SAVED_SEARCHES_TABLE      = local.table_names.saved_searches
      AGENT_RUNS_TABLE          = local.table_names.agent_runs
      OUTBOX_TABLE              = local.table_names.outbox
      SUPABASE_URL              = var.supabase_url
      SUPABASE_JWT_AUD          = var.supabase_jwt_aud
      BEDROCK_MODEL_ID          = var.bedrock_model_id
      BEDROCK_GUARDRAIL_ID      = aws_bedrock_guardrail.agent.guardrail_id
      BEDROCK_GUARDRAIL_VERSION = aws_bedrock_guardrail_version.agent.version
      KNOWLEDGE_BASE_ID         = aws_bedrockagent_knowledge_base.jobs.id
      KB_DATA_SOURCE_ID         = aws_bedrockagent_data_source.jobs.data_source_id
      SES_FROM_EMAIL            = var.ses_from_email
      SES_CONFIGURATION_SET     = aws_sesv2_configuration_set.email.configuration_set_name
      FRONTEND_URL              = local.site_url
      ALERT_MIN_SCORE           = "0.35"
      USER_DAILY_RUN_LIMIT      = "20"
      GLOBAL_DAILY_RUN_LIMIT    = "100"
    }
  }

  depends_on = [
    aws_cloudwatch_log_group.worker,
    aws_iam_role_policy.worker,
  ]
}

resource "aws_lambda_function_event_invoke_config" "worker" {
  function_name          = aws_lambda_function.worker.function_name
  maximum_retry_attempts = 0
}

resource "aws_lambda_event_source_mapping" "jobs_stream" {
  event_source_arn       = aws_dynamodb_table.jobs.stream_arn
  function_name          = aws_lambda_function.worker.arn
  starting_position      = "LATEST"
  batch_size             = 10
  maximum_retry_attempts = 3
}

resource "aws_iam_role" "scheduler" {
  name = "${var.project_name}-scheduler-role"

  assume_role_policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Effect = "Allow"
        Principal = {
          Service = "scheduler.amazonaws.com"
        }
        Action = "sts:AssumeRole"
      },
    ]
  })
}

resource "aws_iam_role_policy" "scheduler" {
  name = "${var.project_name}-scheduler-policy"
  role = aws_iam_role.scheduler.id

  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Effect   = "Allow"
        Action   = "lambda:InvokeFunction"
        Resource = aws_lambda_function.worker.arn
      },
    ]
  })
}

locals {
  scheduled_tasks = {
    outbox_drain = {
      schedule_expression = "cron(* * * * ? *)"
      input               = { task = "outbox_drain" }
    }
    job_maintenance = {
      schedule_expression = "cron(30 7 * * ? *)"
      input               = { task = "job_maintenance" }
    }
    search_alerts = {
      schedule_expression = "cron(0 8 * * ? *)"
      input               = { task = "search_alerts" }
    }
    deadline_reminders = {
      schedule_expression = "cron(5 8 * * ? *)"
      input               = { task = "deadline_reminders" }
    }
    weekly_digest = {
      schedule_expression = "cron(10 8 ? * MON *)"
      input               = { task = "weekly_digest" }
    }
  }
}

resource "aws_scheduler_schedule" "tasks" {
  for_each = local.scheduled_tasks

  name                         = "${var.project_name}-${each.key}"
  schedule_expression          = each.value.schedule_expression
  schedule_expression_timezone = "Asia/Singapore"

  flexible_time_window {
    mode = "OFF"
  }

  target {
    arn      = aws_lambda_function.worker.arn
    role_arn = aws_iam_role.scheduler.arn
    input    = jsonencode(each.value.input)
  }
}
