variable "aws_region" {
  description = "AWS region for the deployment"
  type        = string
  default     = "ap-southeast-2"
}

variable "github_subject_repo" {
  description = "Repository part of the GitHub OIDC subject claim (owner@owner_id/repo@repo_id)"
  type        = string
  default     = "AkashKesav@82647695/Search@1502846091"
}

variable "state_bucket_name" {
  description = "Name of the Terraform state bucket; defaults to job-search-tfstate-<account id>"
  type        = string
  default     = ""
}
