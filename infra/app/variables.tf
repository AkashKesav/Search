variable "aws_region" {
  description = "AWS region for the deployment"
  type        = string
  default     = "ap-southeast-2"
}

variable "project_name" {
  description = "Prefix for resource names"
  type        = string
  default     = "job-search"
}

variable "image_tag" {
  description = "Container image tag to deploy (git commit SHA)"
  type        = string
  default     = "init"
}

variable "supabase_url" {
  description = "Supabase project URL"
  type        = string
  default     = ""
}

variable "supabase_jwt_aud" {
  description = "Supabase JWT audience"
  type        = string
  default     = "authenticated"
}

variable "bedrock_model_id" {
  description = "Bedrock model or inference profile id used by the assistant"
  type        = string
  default     = "au.anthropic.claude-haiku-4-5-20251001-v1:0"
}

variable "embedding_model_arn" {
  description = "Bedrock embedding model ARN for the knowledge base"
  type        = string
  default     = "arn:aws:bedrock:ap-southeast-2::foundation-model/amazon.titan-embed-text-v2:0"
}

variable "ses_from_email" {
  description = "Verified SES sender address"
  type        = string
  default     = "no-reply@example.com"
}

variable "alarm_email" {
  description = "Email address subscribed to alarms and budget notifications"
  type        = string
  default     = ""
}

variable "origin_header_value" {
  description = "Secret header CloudFront sends to the API origin"
  type        = string
  default     = "change-me"
  sensitive   = true
}

variable "monthly_budget_usd" {
  description = "Monthly AWS budget limit in USD"
  type        = number
  default     = 15
}
