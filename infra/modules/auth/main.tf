# Cognito User Pool + Hosted UI, used via the OAuth2 Authorization
# Code + PKCE flow from the PWA (a public client — no client secret).

resource "aws_cognito_user_pool" "this" {
  name = "${var.name_prefix}-users"

  auto_verified_attributes = ["email"]

  password_policy {
    minimum_length    = 12
    require_lowercase = true
    require_uppercase = true
    require_numbers   = true
    require_symbols   = false
  }

  username_attributes = ["email"]

  # No self sign-up: accounts are created with `aws cognito-idp
  # admin-create-user`. The API only ever returns the signed-in user's data,
  # but anyone with an account can spend money on transcription and Claude.
  admin_create_user_config {
    allow_admin_create_user_only = true
  }

  tags = { Name = "${var.name_prefix}-users" }
}

resource "aws_cognito_user_pool_domain" "this" {
  domain       = var.hosted_ui_domain_prefix
  user_pool_id = aws_cognito_user_pool.this.id
}

resource "aws_cognito_user_pool_client" "pwa" {
  name         = "${var.name_prefix}-pwa"
  user_pool_id = aws_cognito_user_pool.this.id

  generate_secret = false # public client (SPA/PWA) — PKCE instead of a client secret

  allowed_oauth_flows_user_pool_client = true
  allowed_oauth_flows                  = ["code"]
  allowed_oauth_scopes                 = ["openid", "email", "profile"]
  supported_identity_providers         = ["COGNITO"]

  # Only the hosted sign-in page. Left unset, Cognito also allows direct password
  # logins, whose tokens can change the password or delete the account; the demo
  # account's password is public.
  explicit_auth_flows = ["ALLOW_REFRESH_TOKEN_AUTH"]

  callback_urls = var.callback_urls
  logout_urls   = var.logout_urls

  prevent_user_existence_errors = "ENABLED"
}
