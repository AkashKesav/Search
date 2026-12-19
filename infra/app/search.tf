resource "aws_s3vectors_vector_bucket" "jobs" {
  vector_bucket_name = "${var.project_name}-vectors-${local.account_id}"
}

resource "aws_s3vectors_index" "jobs" {
  vector_bucket_name = aws_s3vectors_vector_bucket.jobs.vector_bucket_name
  index_name         = "${var.project_name}-jobs"

  data_type       = "float32"
  dimension       = 1024
  distance_metric = "cosine"

  metadata_configuration {
    non_filterable_metadata_keys = ["AMAZON_BEDROCK_TEXT", "AMAZON_BEDROCK_METADATA"]
  }
}

data "aws_iam_policy_document" "kb_assume" {
  statement {
    effect  = "Allow"
    actions = ["sts:AssumeRole"]

    principals {
      type        = "Service"
      identifiers = ["bedrock.amazonaws.com"]
    }

    condition {
      test     = "StringEquals"
      variable = "aws:SourceAccount"
      values   = [local.account_id]
    }
  }
}

resource "aws_iam_role" "kb" {
  name               = "${var.project_name}-kb-role"
  assume_role_policy = data.aws_iam_policy_document.kb_assume.json
}

data "aws_iam_policy_document" "kb" {
  statement {
    sid       = "EmbeddingModel"
    effect    = "Allow"
    actions   = ["bedrock:InvokeModel"]
    resources = ["arn:aws:bedrock:${var.aws_region}::foundation-model/cohere.embed-multilingual-v3"]
  }

  statement {
    sid    = "VectorStore"
    effect = "Allow"
    actions = [
      "s3vectors:GetIndex",
      "s3vectors:GetVectorBucket",
      "s3vectors:ListIndexes",
      "s3vectors:ListVectorBuckets",
      "s3vectors:QueryVectors",
      "s3vectors:GetVectors",
      "s3vectors:PutVectors",
      "s3vectors:DeleteVectors",
    ]
    resources = [
      aws_s3vectors_vector_bucket.jobs.vector_bucket_arn,
      aws_s3vectors_index.jobs.index_arn,
    ]
  }
}

resource "aws_iam_role_policy" "kb" {
  name   = "${var.project_name}-kb-policy"
  role   = aws_iam_role.kb.id
  policy = data.aws_iam_policy_document.kb.json
}

resource "aws_bedrockagent_knowledge_base" "jobs" {
  name     = "${var.project_name}-jobs"
  role_arn = aws_iam_role.kb.arn

  knowledge_base_configuration {
    type = "VECTOR"

    vector_knowledge_base_configuration {
      embedding_model_arn = "arn:aws:bedrock:${var.aws_region}::foundation-model/cohere.embed-multilingual-v3"

      embedding_model_configuration {
        bedrock_embedding_model_configuration {
          dimensions          = 1024
          embedding_data_type = "FLOAT32"
        }
      }
    }
  }

  storage_configuration {
    type = "S3_VECTORS"

    s3_vectors_configuration {
      index_arn = aws_s3vectors_index.jobs.index_arn
    }
  }

  depends_on = [aws_iam_role_policy.kb]
}

resource "aws_bedrockagent_data_source" "jobs" {
  knowledge_base_id = aws_bedrockagent_knowledge_base.jobs.id
  name              = "${var.project_name}-jobs-custom"

  data_source_configuration {
    type = "CUSTOM"
  }
}
