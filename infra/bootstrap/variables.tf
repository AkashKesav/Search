variable "aws_region" {
  description = "AWS region for the deployment"
  type        = string
  default     = "ap-southeast-2"
}

variable "github_repo" {
  description = "GitHub repository allowed to assume the deploy roles, as owner/name"
  type        = string
  default     = "AkashKesav/Search"
}

variable "state_bucket_name" {
  description = "Name of the Terraform state bucket; defaults to job-search-tfstate-<account id>"
  type        = string
  default     = ""
}
