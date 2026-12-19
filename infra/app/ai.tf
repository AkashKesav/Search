resource "aws_bedrock_guardrail" "agent" {
  name                      = "${var.project_name}-agent"
  description               = "Guardrail for the job-search assistant"
  blocked_input_messaging   = "I can't help with that request."
  blocked_outputs_messaging = "I can't share that response."

  content_policy_config {
    filters_config {
      type            = "HATE"
      input_strength  = "HIGH"
      output_strength = "HIGH"
      input_action    = "BLOCK"
      output_action   = "BLOCK"
    }

    filters_config {
      type            = "INSULTS"
      input_strength  = "MEDIUM"
      output_strength = "MEDIUM"
      input_action    = "BLOCK"
      output_action   = "BLOCK"
    }

    filters_config {
      type            = "SEXUAL"
      input_strength  = "MEDIUM"
      output_strength = "MEDIUM"
      input_action    = "BLOCK"
      output_action   = "BLOCK"
    }

    filters_config {
      type            = "VIOLENCE"
      input_strength  = "MEDIUM"
      output_strength = "MEDIUM"
      input_action    = "BLOCK"
      output_action   = "BLOCK"
    }

    filters_config {
      type            = "MISCONDUCT"
      input_strength  = "MEDIUM"
      output_strength = "MEDIUM"
      input_action    = "BLOCK"
      output_action   = "BLOCK"
    }

    filters_config {
      type            = "PROMPT_ATTACK"
      input_strength  = "HIGH"
      output_strength = "NONE"
      input_action    = "BLOCK"
      output_action   = "NONE"
    }

    tier_config {
      tier_name = "CLASSIC"
    }
  }
}

resource "aws_bedrock_guardrail_version" "agent" {
  guardrail_arn = aws_bedrock_guardrail.agent.guardrail_arn
  description   = "Managed by Terraform"
}
