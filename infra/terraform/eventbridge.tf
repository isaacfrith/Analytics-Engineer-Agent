# ─── EventBridge Scheduler Rules ──────────────────────────────────────────────
# One rule per data source, each triggering the orchestrator Lambda.

resource "aws_cloudwatch_event_rule" "pipeline" {
  for_each = var.sources

  name                = "${local.name_prefix}-pipeline-${each.key}"
  description         = "Schedule extraction pipeline for ${each.key}"
  schedule_expression = each.value.schedule

  tags = {
    Source = each.key
  }
}

resource "aws_cloudwatch_event_target" "pipeline" {
  for_each = var.sources

  rule      = aws_cloudwatch_event_rule.pipeline[each.key].name
  target_id = "orchestrator-${each.key}"
  arn       = aws_lambda_function.orchestrator.arn

  input = jsonencode({
    source_name = each.key
    glue_job    = "${local.name_prefix}-extract-${each.key}"
    action      = "extract_and_transform"
  })
}
