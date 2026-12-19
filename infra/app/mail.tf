resource "aws_sesv2_email_identity" "sender" {
  email_identity = var.ses_from_email
}

resource "aws_sesv2_configuration_set" "email" {
  configuration_set_name = "${var.project_name}-email"

  reputation_options {
    reputation_metrics_enabled = true
  }

  sending_options {
    sending_enabled = true
  }
}

resource "aws_sesv2_configuration_set_event_destination" "alerts" {
  configuration_set_name = aws_sesv2_configuration_set.email.configuration_set_name
  event_destination_name = "${var.project_name}-bounces"

  event_destination {
    enabled              = true
    matching_event_types = ["BOUNCE", "COMPLAINT"]

    sns_destination {
      topic_arn = aws_sns_topic.alerts.arn
    }
  }

  depends_on = [aws_sns_topic_policy.alerts]
}
