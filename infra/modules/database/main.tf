# A single small RDS Postgres instance — not Aurora. See docs/decisions/0004.
#
# The master password is managed by RDS itself (manage_master_user_password),
# which creates/rotates a Secrets Manager secret automatically — no
# random_password/aws_secretsmanager_secret resources needed here, and the
# password never appears in Terraform state or plan output.

resource "aws_db_subnet_group" "this" {
  name       = "${var.name_prefix}-db"
  subnet_ids = var.private_subnet_ids
}

resource "aws_db_instance" "this" {
  identifier     = "${var.name_prefix}-db"
  engine         = "postgres"
  engine_version = var.engine_version
  instance_class = var.instance_class

  allocated_storage     = var.allocated_storage_gb
  storage_type           = "gp3"
  storage_encrypted      = true

  db_name  = var.database_name
  username = var.master_username

  manage_master_user_password = true

  db_subnet_group_name   = aws_db_subnet_group.this.name
  vpc_security_group_ids = [var.rds_security_group_id]
  publicly_accessible     = false
  multi_az                = false

  backup_retention_period = var.backup_retention_days
  skip_final_snapshot     = var.skip_final_snapshot
  deletion_protection     = var.deletion_protection

  tags = { Name = "${var.name_prefix}-db" }
}
