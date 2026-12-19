data "aws_caller_identity" "current" {}

locals {
  account_id            = data.aws_caller_identity.current.account_id
  ssm_prefix            = "/${var.project_name}"
  ecr_repository_name   = "${var.project_name}-backend"
  api_function_name     = "${var.project_name}-api"
  worker_function_name  = "${var.project_name}-worker"
  api_log_group_name    = "/aws/lambda/${local.api_function_name}"
  worker_log_group_name = "/aws/lambda/${local.worker_function_name}"

  table_names = {
    users          = aws_dynamodb_table.users.name
    jobs           = aws_dynamodb_table.jobs.name
    applications   = aws_dynamodb_table.applications.name
    saved_searches = aws_dynamodb_table.saved_searches.name
    agent_runs     = aws_dynamodb_table.agent_runs.name
    outbox         = aws_dynamodb_table.outbox.name
  }

  table_arns = [
    aws_dynamodb_table.users.arn,
    aws_dynamodb_table.jobs.arn,
    aws_dynamodb_table.applications.arn,
    aws_dynamodb_table.saved_searches.arn,
    aws_dynamodb_table.agent_runs.arn,
    aws_dynamodb_table.outbox.arn,
  ]

  ssm_parameter_arns = concat(
    [for p in aws_ssm_parameter.secret : p.arn],
    [for p in aws_ssm_parameter.switch : p.arn],
  )

  backend_image_uri = "${aws_ecr_repository.backend.repository_url}:${var.image_tag}"

  site_url = "https://${aws_cloudfront_distribution.site.domain_name}"
}
