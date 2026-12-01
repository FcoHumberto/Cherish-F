# Cherish — Plataforma de Comércio Eletrônico (protótipo acadêmico, Python)

Implementação em **Python (Flask)** do documento de arquitetura *Cherish-Specs*, seguindo a **Arquitetura em Camadas**
(Apresentação → Negócio → Acesso a Dados) com funções orientadas a eventos e adaptadores para serviços externos.

> Protótipo para demonstração: pagamentos, e-mails, autenticação e cofre de segredos são **simulados**. Não use dados reais.

## Como executar localmente

```bash
python -m venv .venv && source .venv/bin/activate     # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python run.py                                          # http://127.0.0.1:5000
```

Sem `DATABASE_URL`, o sistema usa um **SQLite local** (`dados/cherish.db`) — prático para desenvolver. Para usar o
**PostgreSQL** (o banco do projeto), defina as variáveis do `.env.example`:

```bash
export DATABASE_URL=postgresql://cherish:senha@localhost:5432/cherish
export CHERISH_VAULT_MESTRE="um-valor-secreto-e-fixo"
python run.py        # as migrações são aplicadas automaticamente na inicialização
```

Na primeira execução são criados dados fictícios (se `CHERISH_DEMO=1`):

| Perfil    | E-mail                    | Senha      |
|-----------|---------------------------|------------|
| Comprador | `comprador@cherish.demo`  | `Senha1234`|
| Vendedor  | `vendedor@cherish.demo`   | `Senha1234`|

Para testar o pagamento: CPF `529.982.247-25`; cartão `4242 4242 4242 4242` (aprovado) ou `4000 0000 0000 0002` (recusado),
validade futura e CVV qualquer. No PIX, use o botão **“Simular pagamento no app do banco”** (envia um webhook assinado).
Os e-mails (recibo, redefinição de senha, código 2FA) aparecem em **/demo/emails**. O **simulador de transportadora**
(**/demo/logistica**) move o pedido na rota ou o marca como perdido. Para desligar a demonstração: `CHERISH_DEMO=0`.

### Confirmação de entrega (RN05)
Um pedido só vira **“Entregue”** quando os **dois lados** confirmam:
- **Comprador:** em *Meus Pedidos › Detalhes*, botão **Confirmar recebimento**.
- **Vendedor:** em *Meus Produtos › (produto) › Pedidos pendentes*, botão **Confirmar entrega**.

A ordem não importa; cada lado só confirma uma vez e vê se o outro já confirmou. A atualização do status é atômica
(também quando os dois clicam ao mesmo tempo).

### Testes
```bash
python -m unittest discover -s backend/tests -t .                    # SQLite temporário (não precisa de nada instalado)
TEST_DATABASE_URL=postgresql://... python -m unittest discover -s backend/tests -t .   # contra um PostgreSQL de testes
```
> Com `TEST_DATABASE_URL`, os dados desse banco são **apagados** a cada teste: use um banco exclusivo para testes.

## Publicar no Render (PostgreSQL)

O arquivo `render.yaml` descreve tudo (banco + serviço web + segredos):

1. Envie o projeto para o GitHub (o `render.yaml` fica na raiz do repositório).
2. No Render: **New › Blueprint**, escolha o repositório e confirme. Ele cria o PostgreSQL `cherish-db`, o serviço `cherish`,
   liga o `DATABASE_URL` e gera os segredos.
3. No primeiro acesso o sistema aplica as migrações sozinho e (com `CHERISH_DEMO=1`) cria os dados de demonstração.

Sem Blueprint (manual): crie um **PostgreSQL** e um **Web Service** (Python) com
*Build* `pip install -r requirements.txt` e *Start* `gunicorn run:app --workers 2 --threads 4 --timeout 60 --bind 0.0.0.0:$PORT`,
e cadastre as variáveis de ambiente abaixo.

| Variável | Para quê |
|---|---|
| `DATABASE_URL` | URL do PostgreSQL (o Render preenche; use a **Internal Database URL**) |
| `CHERISH_VAULT_MESTRE` | **Obrigatória e fixa.** Cifra telefone, endereço e preferências no banco. Se mudar, esses dados deixam de ser legíveis |
| `CHERISH_SEGREDO_FLASK`, `CHERISH_SEGREDO_JWT` | Assinatura de sessão e tokens (se mudarem, todos são desconectados) |
| `CHERISH_STRIPE_API`, `CHERISH_STRIPE_WEBHOOK`, `CHERISH_POSTMARK_TOKEN` | Segredos dos serviços (simulados) |
| `CHERISH_DEMO` | `1` mantém dados e botões de simulação (necessário para concluir compras, já que o pagamento é simulado) |

Como o disco do Render é efêmero, **tudo fica no PostgreSQL**: usuários, credenciais, pedidos, e-mails simulados e as
**fotos enviadas** (tabela `arquivos`). Nada importante é gravado em `dados/` em produção.

## Estrutura (espelha 5.4 do documento)

```
Cherish-Sistema-F/
├─ run.py                      (gunicorn run:app em produção)
├─ render.yaml                 blueprint do Render (web + PostgreSQL)                      ponto de entrada
├─ backend/
│  ├─ app.py                   fábrica Flask (raiz de composição)
│  ├─ config.py                configurações (PIX 600 s, pastas…)
│  ├─ apresentacao/            CAMADA 1 — telas e controladores
│  │  ├─ rotas_web.py          páginas HTML        ├─ rotas_api.py   API REST /api/v1
│  │  ├─ comum.py              sessão, CSRF, filtros, erros
│  │  ├─ imagens.py            imagem provisória e QR simulado
│  │  ├─ templates/            visual (Jinja)
│  │  └─ static/               css/ js/ img/ (logo e ícones do icons.zip)
│  ├─ negocio/                 CAMADA 2 — regras
│  │  ├─ contas.py  produtos.py  recomendacoes.py  pedidos.py  pagamentos.py  notificacoes.py
│  │  └─ acessibilidade.py  enderecos.py  validacoes.py  erros.py  midia.py  inicializacao.py
│  ├─ acesso_dados/            CAMADA 3 — PostgreSQL (SQLite só em dev/testes) e imagens, via repositórios
│  ├─ integracoes/             adaptadores: auth0, stripe, postmark, vault (simulados)
│  ├─ migrations/              esquema versionado e portável (001 inicial, 002 confirmação do vendedor + persistência)
│  ├─ dados_demo.py            dados fictícios
│  └─ tests/                   testes automatizados (inclui checagem das camadas)
├─ functions_python/           “Azure Functions”: recibo, aviso ao vendedor e expiração do PIX
├─ deploy/                     Dockerfile e job do Nomad (alternativa ao Render)
└─ docs/                       rastreabilidade requisito → código e decisões
```

Regras de camadas (5.5) verificadas por `test_arquitetura.py`: a Apresentação só importa o Negócio; o Acesso a Dados não
conhece o Negócio; não há importação circular entre módulos de negócio.

## Identidade visual
Logo no canto superior esquerdo e, ao lado, o botão sol/lua de troca de tema (claro = padrão; noturno), usando as imagens do
`icons.zip` (`cherish_logo.png`, `theme_switch_light_to_dark.png`, `theme_switch_dark_to_light.png`). No tema noturno o logo
fica sobre um fundo claro para manter a legibilidade.

## Divergências conscientes em relação ao documento
- **Python** no lugar de Java (pedido do projeto); funções por evento em Python, como no documento.
- **PostgreSQL** é o banco de produção (ADR-002), com migrações versionadas. O **SQLite** existe apenas como alternativa
  local/de testes; o SQL dos repositórios é o mesmo (traduzido em `acesso_dados/banco.py`). Telefone, endereço e preferências são gravados **cifrados** (RNF04).
- **Auth0, Stripe, Postmark, Vault e Azure Functions simulados** por adaptadores com as mesmas responsabilidades:
  senha fora da tabela de usuários (tabela `credenciais_auth0`), tokens validados a cada requisição, webhook assinado e idempotente,
  segredos lidos de variáveis de ambiente. Para produção real, troque cada adaptador pelo serviço verdadeiro.
- No PIX é pedido apenas o **CPF** (o QR Code é gerado pelo gateway, não há chave a informar). O QR é **ilustrativo** (não escaneável).
- O recibo por e-mail e o esvaziamento do carrinho ocorrem na **confirmação do pagamento** (fluxo 7.6), não ao fechar a janela.
- A confirmação de entrega do lado da loja é feita pelo **vendedor** (o documento citava “entregador”).
- O tema claro/noturno fica no navegador (localStorage); as demais configurações ficam por usuário (RF32).
- **Excluir conta** anonimiza o registro e retira os produtos de venda, preservando a integridade do histórico de pedidos.
- Metas de RNF01/RNF02/RNF05 (3 s, 160 h/semana, 150 mil acessos) são propostas: exigem teste de carga e infraestrutura real (10.5).
- Autorização extra: vendedor não compra o próprio produto; avaliação só após “Entregue”; limite de tentativas de login.
