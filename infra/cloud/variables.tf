variable "platform" {
  type        = string
  default     = "azure"
  description = "azure (primary) or aws (secondary)."
  validation {
    condition     = contains(["azure", "aws"], var.platform)
    error_message = "platform must be azure or aws."
  }
}

variable "vm_name" {
  type    = string
  default = "rpdw-u2604-c01"
}

variable "operator_username" {
  type    = string
  default = "rpdw"
}

variable "timezone" {
  type    = string
  default = "Africa/Kampala"
}

variable "ssh_public_key" {
  type        = string
  description = "ed25519 public key line; prompted, never committed."
}

variable "tailscale_auth_key" {
  type        = string
  default     = ""
  sensitive   = true
  description = "Single-use, short-lived; empty joins manually after first login."
}

variable "console_password_hash" {
  type        = string
  default     = ""
  sensitive   = true
  description = "SHA-512 crypt hash for console break-glass; empty disables it."
}

variable "admin_cidr" {
  type        = string
  description = "Operator source CIDR allowed to SSH; no TDS inbound anywhere."
}

variable "azure_subscription_id" {
  type    = string
  default = ""
}

variable "azure_location" {
  type    = string
  default = "australiaeast"
}

variable "azure_size" {
  type    = string
  default = "Standard_B2als_v2"
}

variable "aws_region" {
  type    = string
  default = "ap-southeast-2"
}

variable "aws_size" {
  type    = string
  default = "t3.medium"
}

variable "aws_access_key" {
  type    = string
  default = ""
}

variable "aws_secret_key" {
  type    = string
  default = ""
}

variable "os_disk_gb" {
  type    = number
  default = 64
}

variable "swap_gb" {
  type    = number
  default = 4
}
