terraform {
  backend "s3" {
    # Configure during environment bootstrap after explicit approval:
    # bucket         = "datapulse-prod-terraform-state"
    # key            = "datapulse/prod/terraform.tfstate"
    # region         = "us-east-1"
    # dynamodb_table = "datapulse-prod-terraform-locks"
    # encrypt        = true
  }
}
