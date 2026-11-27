-- Esquema inicial (Apêndice A). Sem CPF, número de cartão ou chave PIX (RNF03/RN06).
CREATE TABLE usuarios (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  nome TEXT NOT NULL,
  email TEXT NOT NULL UNIQUE COLLATE NOCASE,          -- RN01
  telefone_cif TEXT NOT NULL,                          -- cifrado via Vault (RNF04)
  tipo TEXT NOT NULL CHECK (tipo IN ('comum','vendedor')),
  endereco_cif TEXT,                                   -- cifrado via Vault
  foto TEXT,
  status TEXT NOT NULL DEFAULT 'ativo',
  criado_em TEXT NOT NULL DEFAULT (datetime('now','localtime'))
);
CREATE TABLE preferencias_usuario (
  usuario_id INTEGER PRIMARY KEY REFERENCES usuarios(id) ON DELETE CASCADE,
  dados_cif TEXT NOT NULL                              -- JSON cifrado (RF32)
);
CREATE TABLE produtos (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  vendedor_id INTEGER NOT NULL REFERENCES usuarios(id),
  nome TEXT NOT NULL,
  descricao TEXT NOT NULL,
  categoria TEXT NOT NULL DEFAULT 'Outros',
  preco_centavos INTEGER NOT NULL CHECK (preco_centavos > 0),
  promocao_percentual INTEGER NOT NULL DEFAULT 0 CHECK (promocao_percentual BETWEEN 0 AND 90),
  estoque INTEGER NOT NULL CHECK (estoque >= 0),       -- nunca negativo
  imagens_json TEXT NOT NULL DEFAULT '[]',
  status TEXT NOT NULL DEFAULT 'ativo',
  criado_em TEXT NOT NULL DEFAULT (datetime('now','localtime'))
);
CREATE INDEX ix_produtos_vendedor ON produtos(vendedor_id);
CREATE INDEX ix_produtos_categoria ON produtos(categoria);
CREATE TABLE comprovantes_produto (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  produto_id INTEGER NOT NULL REFERENCES produtos(id) ON DELETE CASCADE,
  tipo TEXT NOT NULL, referencia TEXT NOT NULL,
  data TEXT NOT NULL DEFAULT (datetime('now','localtime'))
);
CREATE TABLE itens_carrinho (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  usuario_id INTEGER NOT NULL REFERENCES usuarios(id) ON DELETE CASCADE,
  produto_id INTEGER NOT NULL REFERENCES produtos(id) ON DELETE CASCADE,
  quantidade INTEGER NOT NULL CHECK (quantidade > 0),
  UNIQUE (usuario_id, produto_id)                      -- carrinho individual (RF34)
);
CREATE TABLE pedidos (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  comprador_id INTEGER NOT NULL REFERENCES usuarios(id),
  endereco_entrega TEXT NOT NULL,
  data_hora TEXT NOT NULL DEFAULT (datetime('now','localtime'))
);
CREATE TABLE itens_pedido (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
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
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  usuario_id INTEGER NOT NULL REFERENCES usuarios(id),
  pedido_id INTEGER REFERENCES pedidos(id),
  forma TEXT NOT NULL CHECK (forma IN ('pix','cartao')),
  status TEXT NOT NULL CHECK (status IN ('pendente','aprovado','recusado','expirado')),
  valor_centavos INTEGER NOT NULL,
  referencia_stripe TEXT NOT NULL UNIQUE,              -- idempotência (7.7)
  itens_json TEXT NOT NULL,
  endereco_entrega TEXT NOT NULL,
  pix_codigo TEXT,
  expira_em REAL,
  criado_em TEXT NOT NULL DEFAULT (datetime('now','localtime'))
);
CREATE TABLE eventos_stripe (id_evento TEXT PRIMARY KEY, recebido_em TEXT NOT NULL DEFAULT (datetime('now','localtime')));
CREATE TABLE reembolsos (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  item_pedido_id INTEGER NOT NULL UNIQUE REFERENCES itens_pedido(id),   -- RN02
  status TEXT NOT NULL DEFAULT 'solicitado',
  data TEXT NOT NULL DEFAULT (datetime('now','localtime'))
);
CREATE TABLE avaliacoes (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  produto_id INTEGER NOT NULL REFERENCES produtos(id) ON DELETE CASCADE,
  usuario_id INTEGER NOT NULL REFERENCES usuarios(id) ON DELETE CASCADE,
  nota INTEGER NOT NULL CHECK (nota BETWEEN 1 AND 5),
  comentario TEXT NOT NULL DEFAULT '',
  exibir_nome INTEGER NOT NULL DEFAULT 1,
  data TEXT NOT NULL DEFAULT (datetime('now','localtime')),
  UNIQUE (produto_id, usuario_id)
);
CREATE TABLE acessos_recentes (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  usuario_id INTEGER NOT NULL REFERENCES usuarios(id) ON DELETE CASCADE,
  produto_id INTEGER NOT NULL REFERENCES produtos(id) ON DELETE CASCADE,
  data TEXT NOT NULL,
  UNIQUE (usuario_id, produto_id)
);
CREATE TABLE notificacoes (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  vendedor_id INTEGER NOT NULL REFERENCES usuarios(id) ON DELETE CASCADE,
  pedido_id INTEGER, mensagem TEXT NOT NULL,
  lida INTEGER NOT NULL DEFAULT 0,
  data TEXT NOT NULL DEFAULT (datetime('now','localtime'))
);
