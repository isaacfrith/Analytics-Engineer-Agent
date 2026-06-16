# ─── Lambda Orchestrator ──────────────────────────────────────────────────────
# A single Lambda function that orchestrates extraction pipelines.
# Triggered by EventBridge, it:
#   1. Starts the Glue extraction job for the source
#   2. Optionally triggers a Databricks dbt run via the Jobs API

data "archive_file" "orchestrator" {
  type        = "zip"
  source_dir  = "${path.root}/../lambda"
  output_path = "${path.root}/.build/orchestrator.zip"
}

resource "aws_lambda_function" "orchestrator" {
  function_name = "${local.name_prefix}-orchestrator"
  role          = aws_iam_role.lambda_orchestrator.arn
  handler       = "orchestrator.handler"
  runtime       = "python3.12"
  timeout       = 300 # 5 minutes
  memory_size   = 256

  filename         = data.archive_file.orchestrator.output_path
  source_code_hash = data.archive_file.orchestrator.output_base64sha256

  environment {
    variables = {
      S3_RAW_BUCKET      = var.s3_raw_bucket_name
      DATABRICKS_HOST    = var.databricks_host
      ENVIRONMENT        = var.environment
      GLUE_JOB_PREFIX    = "${local.name_prefix}-extract-"
    }
  }

  tags = {
    Name = "Pipeline Orchestrator"
  }
}

resource "aws_lambda_permission" "allow_eventbridge" {
  for_each = var.sources

  statement_id  = "AllowEventBridge-${each.key}"
  action        = "lambda:InvokeFunction"
  function_name = aws_lambda_function.orchestrator.function_name
  principal     = "events.amazonaws.com"
  source_arn    = aws_cloudwatch_event_rule.pipeline[each.key].arn
}
