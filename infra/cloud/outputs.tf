output "platform" {
  value = var.platform
}

output "azure_private_ip" {
  value = local.azure ? azurerm_network_interface.nic[0].private_ip_address : null
}

output "aws_public_ip" {
  value = local.aws ? aws_instance.vm[0].public_ip : null
}

output "management_note" {
  value = "Management is via the tailnet (ssh <operator>@<vm-name>); no TDS port is exposed. Cloud mgmt drop-in is inert by design."
}
