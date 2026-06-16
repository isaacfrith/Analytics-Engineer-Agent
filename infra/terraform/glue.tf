# ─── Glue Python Shell Jobs ────────────────────────────────────────────────────
# One Glue job per data source. Scripts are uploaded to S3 from 01_extraction/.

# Upload extraction scripts to S3 for Glue
resource "aws_s3_object" "glue_scripts" {
  for_each = var.sources

  bucket = aws_s3_bucket.glue_scripts.id
  key    = "${local.glue_scripts_prefix}${each.key}/main.py"
  source = "${path.root}/../../${each.value.glue_script}"
  etag   = filemd5("${path.root}/../../${each.value.glue_script}")
}

# Glue Python shell job for each data source
resource "aws_glue_job" "extraction" {
  for_each = var.sources

  name         = "${local.name_prefix}-extract-${each.key}"
  role_arn     = aws_iam_role.glue_job.arn
  glue_version = "3.0"
  max_retries  = 1
  timeout      = 60 # minutes

  command {
    name            = "pythonshell"
    script_location = "s3://${aws_s3_bucket.glue_scripts.id}/${local.glue_scripts_prefix}${each.key}/main.py"
    python_version  = "3.9"
  }

  default_arguments = {
    "--S3_RAW_BUCKET"       = var.s3_raw_bucket_name
    "--AWS_REGION"          = var.aws_region
    "--SOURCE_NAME"         = each.key
    "--additional-python-modules" = "pandas,pyarrow,requests"

    # Secrets Manager reference for the source API key
    "--SECRET_NAME" = each.value.secret_name
  }

  tags = {
    Source = each.key
  }
}
