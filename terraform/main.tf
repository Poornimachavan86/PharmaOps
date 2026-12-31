terraform {
  required_providers {
    docker = { source = "kreuzwerker/docker", version = "~> 3.0" }
  }
}
provider "docker" {
  host = "npipe:////./pipe/docker_engine"
}
variable "secret_key" {
  type      = string
  sensitive = true
}
resource "docker_container" "app" {
  name  = "pharmaops-tf"
  image = "pharmaops:local"
  env   = ["SECRET_KEY=${var.secret_key}"]
  ports {
    internal = 10000
    external = 10001
  }
}
