terraform {
  backend "s3" {
    # Configure during environment bootstrap after explicit approval:
    # bucket         = "datapulse-dev-terraform-state"
    # key            = "datapulse/dev/terraform.tfstate"
    # region         = "us-east-1"
    # dynamodb_table = "datapulse-dev-terraform-locks"
    # encrypt        = true
  }
}
