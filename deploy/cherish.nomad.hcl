# Exemplo de job do HashiCorp Nomad (4.3 / 8.1). Ajuste imagem, volume e variáveis do Vault.
job "cherish" {
  datacenters = ["dc1"]
  group "web" {
    count = 3                                  # várias instâncias (8.6)
    network { port "http" { to = 8000 } }
    task "app" {
      driver = "docker"
      config { image = "cherish:1.0"  ports = ["http"] }
      env {
        CHERISH_DEMO = "0"
        # DATABASE_URL e CHERISH_VAULT_MESTRE devem vir do Vault/variáveis do Nomad (template stanza)
      }
      resources { cpu = 500  memory = 512 }
    }
  }
}
