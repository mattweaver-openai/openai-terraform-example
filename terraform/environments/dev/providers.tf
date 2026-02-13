terraform {
  required_version = ">= 1.6.0"

  required_providers {
    azurerm = {
      source  = "hashicorp/azurerm"
      version = ">= 3.116.0"
    }
    azapi = {
      source  = "Azure/azapi"
      version = ">= 2.0.0"
    }
    external = {
      source  = "hashicorp/external"
      version = ">= 2.3.0"
    }
  }

  # Configure backend with -backend-config values in CI/CD.
  backend "azurerm" {}
}

provider "azurerm" {
  features {}
}

provider "azapi" {}
