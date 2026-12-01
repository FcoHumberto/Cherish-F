-- 1) RN05: a confirmação de entrega passa a ser feita pelo VENDEDOR (antes simulada por "entregador").
ALTER TABLE itens_pedido RENAME COLUMN entregador_confirmou TO vendedor_confirmou;

-- 2) Persistência no banco (o disco do Render é efêmero): credenciais do provedor de identidade
--    (simulado), arquivos enviados (fotos) e caixa de saída de e-mails.
CREATE TABLE credenciais_auth0 (
  usuario_id INTEGER PRIMARY KEY,
  senha_hash TEXT NOT NULL
);
CREATE TABLE arquivos (
  nome TEXT PRIMARY KEY,
  tipo_mime TEXT NOT NULL,
  dados {BLOB} NOT NULL,
  criado_em {TS} NOT NULL DEFAULT {NOW}
);
CREATE TABLE emails_enviados (
  id {PK},
  data {TS} NOT NULL DEFAULT {NOW},
  para TEXT NOT NULL,
  assunto TEXT NOT NULL,
  corpo TEXT NOT NULL
);
CREATE INDEX ix_emails_para ON emails_enviados (lower(para));
