locals {
  azure = var.platform == "azure"
  aws   = var.platform == "aws"

  # One bootstrap, two mechanisms: literal token replacement over the committed
  # template. replace() touches only __TOKEN__ literals; shell $name/$(...) pass through.
  template = file("${path.module}/../cloud-init/user-data.yml")
  rendered = replace(
    replace(
      replace(
        replace(
          replace(
            replace(
              replace(
                replace(
                  replace(
                    replace(
                      replace(
                        replace(
                          replace(local.template, "__TIMEZONE__", var.timezone),
                          "__OPERATOR_USERNAME__", var.operator_username),
                        "__SSH_PUBLIC_KEY__", var.ssh_public_key),
                      "__TS_AUTHKEY__", var.tailscale_auth_key),
                    "__CONSOLE_PASSWORD_HASH__", var.console_password_hash),
                  "__MGMT_MAC__", "00:00:00:00:00:00"),
                "__MGMT_IP__", "127.0.0.1"),
              "__MGMT_PREFIX__", "8"),
            "__SWAP_BYTES__", tostring(var.swap_gb * 1073741824)),
          "__MIN_VCPU__", "2"),
        "__MIN_RAM_GB__", "4"),
      "__MIN_DISK_GB__", "40"),
    "__VM_NAME__", var.vm_name)

  # Fail fast on a starved size, mirroring the Hyper-V preflight.
  azure_sizes = {
    Standard_B2als_v2 = { vcpu = 2, ram = 4 }
    Standard_B2s      = { vcpu = 2, ram = 4 }
    Standard_D2as_v5  = { vcpu = 2, ram = 8 }
  }

  aws_sizes = {
    "t3.medium" = { vcpu = 2, ram = 4 }
    "t3.large"  = { vcpu = 2, ram = 8 }
  }
}

# ---------------- Azure (primary) ----------------
resource "azurerm_resource_group" "rg" {
  count    = local.azure ? 1 : 0
  name     = "${var.vm_name}-rg"
  location = var.azure_location
}

resource "azurerm_virtual_network" "vnet" {
  count               = local.azure ? 1 : 0
  name                = "${var.vm_name}-vnet"
  address_space       = ["10.10.0.0/16"]
  location            = azurerm_resource_group.rg[0].location
  resource_group_name = azurerm_resource_group.rg[0].name
}

resource "azurerm_subnet" "subnet" {
  count                = local.azure ? 1 : 0
  name                 = "${var.vm_name}-subnet"
  resource_group_name  = azurerm_resource_group.rg[0].name
  virtual_network_name = azurerm_virtual_network.vnet[0].name
  address_prefixes     = ["10.10.1.0/24"]
}

resource "azurerm_network_security_group" "nsg" {
  count               = local.azure ? 1 : 0
  name                = "${var.vm_name}-nsg"
  location            = azurerm_resource_group.rg[0].location
  resource_group_name = azurerm_resource_group.rg[0].name

  security_rule {
    name                       = "ssh-from-operator"
    priority                   = 100
    direction                  = "Inbound"
    access                     = "Allow"
    protocol                   = "Tcp"
    source_port_range          = "*"
    destination_port_range     = "22"
    source_address_prefix      = var.admin_cidr
    destination_address_prefix = "*"
  }
}

resource "azurerm_network_interface" "nic" {
  count               = local.azure ? 1 : 0
  name                = "${var.vm_name}-nic"
  location            = azurerm_resource_group.rg[0].location
  resource_group_name = azurerm_resource_group.rg[0].name

  ip_configuration {
    name                          = "primary"
    subnet_id                     = azurerm_subnet.subnet[0].id
    private_ip_address_allocation = "Dynamic"
  }
}

resource "azurerm_network_interface_security_group_association" "nsg_assoc" {
  count                     = local.azure ? 1 : 0
  network_interface_id      = azurerm_network_interface.nic[0].id
  network_security_group_id = azurerm_network_security_group.nsg[0].id
}

resource "azurerm_linux_virtual_machine" "vm" {
  count               = local.azure ? 1 : 0
  name                = var.vm_name
  resource_group_name = azurerm_resource_group.rg[0].name
  location            = azurerm_resource_group.rg[0].location
  size                = var.azure_size
  admin_username      = var.operator_username
  network_interface_ids = [azurerm_network_interface.nic[0].id]

  admin_ssh_key {
    username   = var.operator_username
    public_key = var.ssh_public_key
  }

  disable_password_authentication = true
  custom_data                     = base64encode(local.rendered)

  os_disk {
    name                 = "${var.vm_name}-os"
    caching              = "ReadWrite"
    storage_account_type = "Standard_LRS"
    disk_size_gb         = var.os_disk_gb
  }

  source_image_reference {
    publisher = "Canonical"
    offer     = "ubuntu-26_04-lts"
    sku       = "server"
    version   = "latest"
  }

  lifecycle {
    precondition {
      condition     = contains(keys(local.azure_sizes), var.azure_size) && local.azure_sizes[var.azure_size].vcpu >= 2 && local.azure_sizes[var.azure_size].ram >= 4
      error_message = "azure_size must be an allowed x86_64 size meeting the 2 vCPU / 4 GB floor."
    }
  }
}

resource "azurerm_managed_disk" "swap" {
  count                = local.azure ? 1 : 0
  name                 = "${var.vm_name}-swap"
  location             = azurerm_resource_group.rg[0].location
  resource_group_name  = azurerm_resource_group.rg[0].name
  storage_account_type = "Standard_LRS"
  create_option        = "Empty"
  disk_size_gb         = var.swap_gb
}

resource "azurerm_virtual_machine_data_disk_attachment" "swap" {
  count              = local.azure ? 1 : 0
  managed_disk_id    = azurerm_managed_disk.swap[0].id
  virtual_machine_id = azurerm_linux_virtual_machine.vm[0].id
  lun                = 10
  caching            = "None"
}

# ---------------- AWS (secondary) ----------------
data "aws_ami" "ubuntu" {
  count       = local.aws ? 1 : 0
  most_recent = true
  owners      = ["099720109477"]

  filter {
    name   = "name"
    values = ["ubuntu/images/hvm-ssd-gp3/ubuntu-resolute-26.04-amd64-server-*"]
  }
  filter {
    name   = "virtualization-type"
    values = ["hvm"]
  }
}

resource "aws_vpc" "vpc" {
  count      = local.aws ? 1 : 0
  cidr_block = "10.20.0.0/16"
  tags       = { Name = "${var.vm_name}-vpc" }
}

resource "aws_subnet" "subnet" {
  count             = local.aws ? 1 : 0
  vpc_id            = aws_vpc.vpc[0].id
  cidr_block        = "10.20.1.0/24"
  availability_zone = "${var.aws_region}a"
  tags              = { Name = "${var.vm_name}-subnet" }
}

resource "aws_security_group" "sg" {
  count  = local.aws ? 1 : 0
  name   = "${var.vm_name}-sg"
  vpc_id = aws_vpc.vpc[0].id

  ingress {
    description = "SSH from operator only"
    from_port   = 22
    to_port     = 22
    protocol    = "tcp"
    cidr_blocks = [var.admin_cidr]
  }
  egress {
    from_port   = 0
    to_port     = 0
    protocol    = "-1"
    cidr_blocks = ["0.0.0.0/0"]
  }
}

resource "aws_key_pair" "key" {
  count      = local.aws ? 1 : 0
  key_name   = "${var.vm_name}-key"
  public_key = var.ssh_public_key
}

resource "aws_instance" "vm" {
  count                       = local.aws ? 1 : 0
  ami                         = data.aws_ami.ubuntu[0].id
  instance_type               = var.aws_size
  key_name                    = aws_key_pair.key[0].key_name
  subnet_id                   = aws_subnet.subnet[0].id
  vpc_security_group_ids      = [aws_security_group.sg[0].id]
  associate_public_ip_address = true
  user_data                   = local.rendered

  root_block_device {
    volume_size = var.os_disk_gb
    volume_type = "gp3"
  }

  tags = { Name = var.vm_name }

  lifecycle {
    precondition {
      condition     = contains(keys(local.aws_sizes), var.aws_size) && local.aws_sizes[var.aws_size].vcpu >= 2 && local.aws_sizes[var.aws_size].ram >= 4
      error_message = "aws_size must be an allowed x86_64 size meeting the 2 vCPU / 4 GB floor."
    }
  }
}

resource "aws_ebs_volume" "swap" {
  count             = local.aws ? 1 : 0
  availability_zone = aws_instance.vm[0].availability_zone
  size              = var.swap_gb
  type              = "gp3"
  tags              = { Name = "${var.vm_name}-swap" }
}

resource "aws_volume_attachment" "swap" {
  count       = local.aws ? 1 : 0
  device_name = "/dev/sdf"
  volume_id   = aws_ebs_volume.swap[0].id
  instance_id = aws_instance.vm[0].id
}
