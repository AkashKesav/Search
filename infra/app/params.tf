locals {
  ssm_secret_parameter_names = [
    "SUPABASE_SERVICE_KEY",
    "UNSUBSCRIBE_SIGNING_KEY",
    "ORIGIN_HEADER",
  ]

  ssm_switch_parameter_names = [
    "AGENT_ENABLED",
    "EMAIL_ENABLED",
  ]
}

resource "aws_ssm_parameter" "secret" {
  for_each = toset(local.ssm_secret_parameter_names)

  name  = "${local.ssm_prefix}/${each.key}"
  type  = "SecureString"
  value = "unset"

  lifecycle {
    ignore_changes = [value]
  }
}

resource "aws_ssm_parameter" "switch" {
  for_each = toset(local.ssm_switch_parameter_names)

  name  = "${local.ssm_prefix}/${each.key}"
  type  = "String"
  value = "true"

  lifecycle {
    ignore_changes = [value]
  }
}
