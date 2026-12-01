-- Esquema inicial (Apêndice A). Sem CPF, número de cartão ou chave PIX (RNF03/RN06).
-- Portável: os tokens {PK}, {TS}, {NOW}, {REAL} e {BLOB} são trocados por dialeto em acesso_dados/banco.py.
CREATE TABLE usuarios (
  id {PK},
  nome TEXT NOT NULL,
  email TEXT NOT NULL,                                 -- único sem diferenciar maiúsculas (RN01), ver índice abaixo
  telefone_cif TEXT NOT NULL,                          -- cifrado via Vault (RNF04)
  tipo TEXT NOT NULL CHECK (tipo IN ('comum','vendedor')),
  endereco_cif TEXT,                                   -- cifrado via Vault
  foto TEXT,
  status TEXT NOT NULL DEFAULT 'ativo',
  criado_em {TS} NOT NULL DEFAULT {NOW}
);
CREATE TABLE preferencias_usuario (
  usuario_id INTEGER PRIMARY KEY REFERENCES usuarios(id) ON DELETE CASCADE,
  dados_cif TEXT NOT NULL                              -- JSON cifrado (RF32)
);
CREATE TABLE produtos (
  id {PK},
  vendedor_id INTEGER NOT NULL REFERENCES usuarios(id),
  nome TEXT NOT NULL,
  descricao TEXT NOT NULL,
  categoria TEXT NOT NULL DEFAULT 'Outros',
  preco_centavos INTEGER NOT NULL CHECK (preco_centavos > 0),
  promocao_percentual INTEGER NOT NULL DEFAULT 0 CHECK (promocao_percentual BETWEEN 0 AND 90),
  estoque INTEGER NOT NULL CHECK (estoque >= 0),       -- nunca negativo
  imagens_json TEXT NOT NULL DEFAULT '[]',
  status TEXT NOT NULL DEFAULT 'ativo',
  criado_em {TS} NOT NULL DEFAULT {NOW}
);
CREATE UNIQUE INDEX ux_usuarios_email ON usuarios (lower(email));
CREATE INDEX ix_produtos_vendedor ON produtos(vendedor_id);
CREATE INDEX ix_produtos_categoria ON produtos(categoria);
CREATE TABLE comprovantes_produto (
  id {PK},
  produto_id INTEGER NOT NULL REFERENCES produtos(id) ON DELETE CASCADE,
  tipo TEXT NOT NULL, referencia TEXT NOT NULL,
  data {TS} NOT NULL DEFAULT {NOW}
);
CREATE TABLE itens_carrinho (
  id {PK},
  usuario_id INTEGER NOT NULL REFERENCES usuarios(id) ON DELETE CASCADE,
  produto_id INTEGER NOT NULL REFERENCES produtos(id) ON DELETE CASCADE,
  quantidade INTEGER NOT NULL CHECK (quantidade > 0),
  UNIQUE (usuario_id, produto_id)                      -- carrinho individual (RF34)
);
CREATE TABLE pedidos (
  id {PK},
  comprador_id INTEGER NOT NULL REFERENCES usuarios(id),
  endereco_entrega TEXT NOT NULL,
  data_hora {TS} NOT NULL DEFAULT {NOW}
);
CREATE TABLE itens_pedido (
  id {PK},
  pedido_id INTEGER NOT NULL REFERENCES pedidos(id),
  produto_id INTEGER NOT NULL REFERENCES produtos(id),
  preco_unitario_centavos INTEGER NOT NULL,
  quantidade INTEGER NOT NULL,
  status TEXT NOT NULL DEFAULT 'Pendente'
    CHECK (status IN ('Entregue','Pendente','Perdido','Reembolso solicitado')),   -- RN04
  entregador_confirmou INTEGER NOT NULL DEFAULT 0,     -- RN05
  cliente_confirmou INTEGER NOT NULL DEFAULT 0,
  estado TEXT, cidade TEXT, bairro TEXT, previsao_entrega TEXT
);
CREATE INDEX ix_itens_pedido_produto ON itens_pedido(produto_id);
CREATE TABLE pagamentos (
  id {PK},
  usuario_id INTEGER NOT NULL REFERENCES usuarios(id),
  pedido_id INTEGER REFERENCES pedidos(id),
  forma TEXT NOT NULL CHECK (forma IN ('pix','cartao')),
  status TEXT NOT NULL CHECK (status IN ('pendente','aprovado','recusado','expirado')),
  valor_centavos INTEGER NOT NULL,
  referencia_stripe TEXT NOT NULL UNIQUE,              -- idempotência (7.7)
  itens_json TEXT NOT NULL,
  endereco_entrega TEXT NOT NULL,
  pix_codigo TEXT,
  expira_em {REAL},
  criado_em {TS} NOT NULL DEFAULT {NOW}
);
CREATE TABLE eventos_stripe (id_evento TEXT PRIMARY KEY, recebido_em {TS} NOT NULL DEFAULT {NOW});
CREATE TABLE reembolsos (
  id {PK},
  item_pedido_id INTEGER NOT NULL UNIQUE REFERENCES itens_pedido(id),   -- RN02
  status TEXT NOT NULL DEFAULT 'solicitado',
  data {TS} NOT NULL DEFAULT {NOW}
);
CREATE TABLE avaliacoes (
  id {PK},
  produto_id INTEGER NOT NULL REFERENCES produtos(id) ON DELETE CASCADE,
  usuario_id INTEGER NOT NULL REFERENCES usuarios(id) ON DELETE CASCADE,
  nota INTEGER NOT NULL CHECK (nota BETWEEN 1 AND 5),
  comentario TEXT NOT NULL DEFAULT '',
  exibir_nome INTEGER NOT NULL DEFAULT 1,
  data {TS} NOT NULL DEFAULT {NOW},
  UNIQUE (produto_id, usuario_id)
);
CREATE TABLE acessos_recentes (
  id {PK},
  usuario_id INTEGER NOT NULL REFERENCES usuarios(id) ON DELETE CASCADE,
  produto_id INTEGER NOT NULL REFERENCES produtos(id) ON DELETE CASCADE,
  data TEXT NOT NULL,
  UNIQUE (usuario_id, produto_id)
);
CREATE TABLE notificacoes (
  id {PK},
  vendedor_id INTEGER NOT NULL REFERENCES usuarios(id) ON DELETE CASCADE,
  pedido_id INTEGER, mensagem TEXT NOT NULL,
  lida INTEGER NOT NULL DEFAULT 0,
  data {TS} NOT NULL DEFAULT {NOW}
);
