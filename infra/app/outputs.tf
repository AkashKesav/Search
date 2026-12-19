output "table_names" {
  value = {
    users          = aws_dynamodb_table.users.name
    jobs           = aws_dynamodb_table.jobs.name
    applications   = aws_dynamodb_table.applications.name
    saved_searches = aws_dynamodb_table.saved_searches.name
    agent_runs     = aws_dynamodb_table.agent_runs.name
    outbox         = aws_dynamodb_table.outbox.name
  }
}

output "table_arns" {
  value = {
    users          = aws_dynamodb_table.users.arn
    jobs           = aws_dynamodb_table.jobs.arn
    applications   = aws_dynamodb_table.applications.arn
    saved_searches = aws_dynamodb_table.saved_searches.arn
    agent_runs     = aws_dynamodb_table.agent_runs.arn
    outbox         = aws_dynamodb_table.outbox.arn
  }
}

output "ssm_parameter_names" {
  value = {
    secrets  = [for p in aws_ssm_parameter.secret : p.name]
    switches = [for p in aws_ssm_parameter.switch : p.name]
  }
}

output "ecr_repository_url" {
  value = aws_ecr_repository.backend.repository_url
}

output "api_endpoint" {
  value = aws_apigatewayv2_api.http.api_endpoint
}

output "site_bucket_name" {
  value = aws_s3_bucket.site.bucket
}

output "cloudfront_domain_name" {
  value = aws_cloudfront_distribution.site.domain_name
}

output "cloudfront_distribution_id" {
  value = aws_cloudfront_distribution.site.id
}

output "api_function_name" {
  value = aws_lambda_function.api.function_name
}

output "worker_function_name" {
  value = aws_lambda_function.worker.function_name
}

output "knowledge_base_id" {
  value = aws_bedrockagent_knowledge_base.jobs.id
}

output "kb_data_source_id" {
  value = aws_bedrockagent_data_source.jobs.data_source_id
}

output "guardrail_id" {
  value = aws_bedrock_guardrail.agent.guardrail_id
}

output "guardrail_version" {
  value = aws_bedrock_guardrail_version.agent.version
}

output "alerts_topic_arn" {
  value = aws_sns_topic.alerts.arn
}
