# Rastreabilidade: requisito → implementação

| Requisito | Onde está |
|---|---|
| RF01–RF02, RN01 | `negocio/contas.py` (`cadastrar`, `entrar`), `templates/cadastro.html`, `login.html` |
| RF01.1 / RF21.1 (máscaras) | `static/js/cherish.js` (telefone, CPF só números) + `negocio/validacoes.py` |
| RF03, RF03.1 | `contas.esqueci_senha / redefinir_senha` (link por e-mail, uso único) |
| RF04 | aviso após login em `rotas_web.login` |
| RF05–RF07, RN03 | `contas.editar / excluir` exigem `confirmado`; modal em `cherish.js` |
| RF08–RF09, RF38 | `comum.exige_login / exige_vendedor`, `templates/base.html` |
| RF10–RF11, RF14, RF15 | `negocio/produtos.py`, `meus_produtos.html`, `produto_novo.html`, `produto_editar.html` |
| RF12 | `pedidos.registrar_pedido` (baixa de estoque na mesma transação) |
| RF13 | `functions_python/funcoes.py::compra_concluida` + `notificacoes.py` |
| RF16, RF26 | `negocio/recomendacoes.py` |
| RF17–RF18.2, RF34 | `pedidos.py` (carrinho individual), `carrinho.html`, botão no `base.html` |
| RF19–RF22 | `entrega.html`, `recibo.html`, `pagamento.html`, `pix.html`, `negocio/pagamentos.py` |
| RF21.3 | `config.PIX_TEMPO_SEGUNDOS`, `pagamentos.expirar_*`, `functions_python/agendador.py`, `pix.js` |
| RF23–RF25, RN02, RN04 | `negocio/pedidos.py`, `meus_pedidos.html`, `pedido_detalhes.html` |
| RN05 (confirmação dos dois lados) | `pedidos.confirmar_recebimento` (comprador) e `pedidos.confirmar_entrega_vendedor` (vendedor), `repositorio_pedidos.marcar_entregue_se_confirmado`, `produto_editar.html`, `test_entrega_vendedor.py` |
| RF27–RF32, RN07, RNF06 | `contas.py`, `negocio/acessibilidade.py`, `perfil.html`, `configuracoes.html`, `acessibilidade.html` |
| RF33 | botão “Voltar” com destino fixo (árvore de páginas, sem laços) em `rotas_web.py` |
| RF35–RF37 | `base.html`, `static/img`, `cherish.js` |
| RNF03, RN06 | `integracoes/stripe_adapter.py` + teste CT12 (`test_negocio.py`) |
| RNF04 | `integracoes/vault_adapter.py`, repositórios de usuários e preferências |
| ADR-002 (PostgreSQL) | `acesso_dados/banco.py`, `migrations/`, `render.yaml`, `tests/test_banco.py` |
| RNF07 | pastas por camada + `tests/test_arquitetura.py` |
| RN08, RN09 | autorização por propriedade (`pedidos.detalhes`, `produtos._produto_do_vendedor`) |

## Mapeamento dos casos de teste (Apêndice B)
CT01–CT14 → `backend/tests/test_negocio.py`, `test_web.py`, `test_entrega_vendedor.py` e `test_banco.py` (CT13/CT14 são testes de carga/disponibilidade e dependem de infraestrutura real).
