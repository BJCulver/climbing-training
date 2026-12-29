# The main API: FastAPI (wrapped by Mangum) on Lambda, behind an API
# Gateway HTTP API with a JWT authorizer validating Cognito tokens.
#
# Zips whatever is in var.source_dir as the whole deployment package.
# source_dir is expected to be a *built* directory (app code + its
# pip dependencies installed alongside it, not the raw api/ source) —
# see api/build.sh. Revisit packaging (a Lambda layer for dependencies,
# so each function's own zip stays small) once this gets unwieldy.

data "archive_file" "lambda_package" {
  type        = "zip"
  source_dir  = var.source_dir
  output_path = "${path.module}/.build/api-lambda.zip"
  excludes    = ["tests", "__pycache__", ".venv"]
}

resource "aws_lambda_function" "api" {
  function_name = "${var.name_prefix}-api"
  role          = aws_iam_role.lambda_exec.arn

  filename         = data.archive_file.lambda_package.output_path
  source_code_hash = data.archive_file.lambda_package.output_base64sha256

  handler     = "app.main.handler"
  runtime     = "python3.12"
  timeout     = var.lambda_timeout_seconds
  memory_size = var.lambda_memory_mb

  environment {
    variables = merge(
      { for k, v in var.table_names : "TABLE_${upper(k)}" => v },
      { AUDIO_BUCKET = var.audio_bucket_name },
      var.claude_env,
    )
  }
}

resource "aws_apigatewayv2_api" "this" {
  name          = "${var.name_prefix}-api"
  protocol_type = "HTTP"

  # API Gateway answers preflights from this — see the routes below for
  # why there's deliberately no ANY/OPTIONS route.
  cors_configuration {
    allow_origins = var.cors_allowed_origins
    allow_methods = ["GET", "POST", "PUT", "PATCH", "DELETE"]
    allow_headers = ["authorization", "content-type"]
    max_age       = 3600
  }
}

resource "aws_apigatewayv2_stage" "default" {
  api_id      = aws_apigatewayv2_api.this.id
  name        = "$default"
  auto_deploy = true

  # Far above one person's use; caps what someone hammering the API can cost.
  default_route_settings {
    throttling_rate_limit  = 20 # requests per second, sustained
    throttling_burst_limit = 50
  }

  # Each call writes to the log, and the guest login is public.
  route_settings {
    route_key              = aws_apigatewayv2_route.client_errors.route_key
    throttling_rate_limit  = 1
    throttling_burst_limit = 5
  }
}

resource "aws_apigatewayv2_integration" "lambda" {
  api_id                 = aws_apigatewayv2_api.this.id
  integration_type       = "AWS_PROXY"
  integration_uri        = aws_lambda_function.api.invoke_arn
  payload_format_version = "2.0"
}

resource "aws_apigatewayv2_authorizer" "cognito" {
  api_id           = aws_apigatewayv2_api.this.id
  authorizer_type  = "JWT"
  identity_sources = ["$request.header.Authorization"]
  name             = "${var.name_prefix}-cognito-jwt"

  jwt_configuration {
    audience = [var.cognito_client_id]
    issuer   = "https://cognito-idp.${var.region}.amazonaws.com/${var.cognito_user_pool_id}"
  }
}

# Explicit methods, not "ANY": an ANY route also matches OPTIONS, so the
# JWT authorizer would 401 every CORS preflight (browsers never send a
# token on OPTIONS). With no OPTIONS route, API Gateway answers preflights
# itself from cors_configuration.
resource "aws_apigatewayv2_route" "proxy" {
  for_each  = toset(["GET", "POST", "PUT", "PATCH", "DELETE"])
  api_id    = aws_apigatewayv2_api.this.id
  route_key = "${each.key} /{proxy+}"
  target    = "integrations/${aws_apigatewayv2_integration.lambda.id}"

  authorization_type = "JWT"
  authorizer_id      = aws_apigatewayv2_authorizer.cognito.id
}

# Same as the POST route above; separate only so it can have its own limit.
resource "aws_apigatewayv2_route" "client_errors" {
  api_id    = aws_apigatewayv2_api.this.id
  route_key = "POST /client-errors"
  target    = "integrations/${aws_apigatewayv2_integration.lambda.id}"

  authorization_type = "JWT"
  authorizer_id      = aws_apigatewayv2_authorizer.cognito.id
}

resource "aws_lambda_permission" "apigw" {
  statement_id  = "AllowAPIGatewayInvoke"
  action        = "lambda:InvokeFunction"
  function_name = aws_lambda_function.api.function_name
  principal     = "apigateway.amazonaws.com"
  source_arn    = "${aws_apigatewayv2_api.this.execution_arn}/*/*"
}
