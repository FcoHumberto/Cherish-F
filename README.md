# Cherish — Plataforma de Comércio Eletrônico (protótipo acadêmico, Python)

Implementação em **Python (Flask)** do documento de arquitetura *Cherish-Specs*, seguindo a **Arquitetura em Camadas**
(Apresentação → Negócio → Acesso a Dados) com funções orientadas a eventos e adaptadores para serviços externos.

> Protótipo para demonstração: pagamentos, e-mails, autenticação e cofre de segredos são **simulados**. Não use dados reais.

## Como executar

```bash
python -m venv .venv && source .venv/bin/activate     # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python run.py                                          # http://127.0.0.1:5000
```

Na primeira execução são criados dados fictícios (`dados/`):

| Perfil    | E-mail                    | Senha      |
|-----------|---------------------------|------------|
| Comprador | `comprador@cherish.demo`  | `Senha1234`|
| Vendedor  | `vendedor@cherish.demo`   | `Senha1234`|

Para testar o pagamento: CPF `529.982.247-25`; cartão `4242 4242 4242 4242` (aprovado) ou `4000 0000 0000 0002` (recusado),
validade futura e CVV qualquer. No PIX, use o botão **“Simular pagamento no app do banco”** (envia um webhook assinado).
Os e-mails (recibo, redefinição de senha, código 2FA) aparecem em **/demo/emails**. O **simulador de transportadora**
(**/demo/logistica**) move o pedido na rota, marca como perdido ou confirma como entregador (RN05).
Para desligar os recursos de demonstração: `CHERISH_DEMO=0`.

Testes (53 casos, mapeados ao Apêndice B): `python -m unittest discover -s backend/tests -t .`

## Estrutura (espelha 5.4 do documento)

```
Cherish-Sistema/
├─ run.py                      ponto de entrada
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
│  ├─ acesso_dados/            CAMADA 3 — banco e arquivos (repositórios)
│  ├─ integracoes/             adaptadores: auth0, stripe, postmark, vault (simulados)
│  ├─ migrations/              evolução versionada do esquema
│  ├─ dados_demo.py            dados fictícios
│  └─ tests/                   testes automatizados (inclui checagem das camadas)
├─ functions_python/           “Azure Functions”: recibo, aviso ao vendedor e expiração do PIX
├─ deploy/                     Dockerfile e job do Nomad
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
- **SQLite** no protótipo em vez de PostgreSQL: o SQL é padrão e isolado nos repositórios; trocar o driver em
  `acesso_dados/banco.py` migra para PostgreSQL. Telefone, endereço e preferências são gravados **cifrados** (RNF04).
- **Auth0, Stripe, Postmark, Vault e Azure Functions simulados** por adaptadores com as mesmas responsabilidades:
  senha fora da tabela de usuários, tokens validados a cada requisição, webhook assinado e idempotente, chave de API só no cofre.
- No PIX é pedido apenas o **CPF** (o QR Code é gerado pelo gateway, não há chave a informar). O QR é **ilustrativo** (não escaneável).
- O recibo por e-mail e o esvaziamento do carrinho ocorrem na **confirmação do pagamento** (fluxo 7.6), não ao fechar a janela.
- O tema claro/noturno fica no navegador (localStorage); as demais configurações ficam por usuário (RF32).
- **Excluir conta** anonimiza o registro e retira os produtos de venda, preservando a integridade do histórico de pedidos.
- Metas de RNF01/RNF02/RNF05 (3 s, 160 h/semana, 150 mil acessos) são propostas: exigem teste de carga e infraestrutura real (10.5).
- Autorização extra: vendedor não compra o próprio produto; avaliação só após “Entregue”; limite de tentativas de login.
