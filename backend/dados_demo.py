"""Dados fictícios para demonstração (nenhuma informação real — premissa 2.8)."""
from backend.acesso_dados import banco
from backend.negocio import contas, produtos

SENHA = "Senha1234"
_PRODUTOS = [
    ("Caneca de cerâmica artesanal", "Caneca de 300 ml feita à mão, esmaltada, própria para micro-ondas e lava-louças.", "Casa", "39,90", 25, 0),
    ("Vaso de barro decorativo", "Vaso médio de barro queimado, ideal para suculentas e cactos. Acabamento rústico.", "Casa", "54,00", 12, 10),
    ("Jogo de toalhas de algodão", "Conjunto com 4 toalhas de banho 100% algodão, secagem rápida e muito macias.", "Casa", "129,90", 8, 15),
    ("Vela aromática de lavanda", "Vela de soja com 40 horas de duração e aroma suave de lavanda.", "Casa", "32,50", 40, 0),
    ("Camiseta básica de algodão", "Camiseta unissex em algodão penteado, corte reto e toque macio.", "Moda", "59,90", 30, 20),
    ("Bolsa de tecido reutilizável", "Ecobag resistente com alça reforçada, comporta até 10 kg.", "Moda", "24,90", 50, 0),
    ("Fone de ouvido com fio", "Fone intra-auricular com microfone e cabo de 1,2 m. Conector P2.", "Eletrônicos", "45,00", 20, 0),
    ("Carregador portátil 10.000 mAh", "Power bank compacto com duas saídas USB e indicador de carga.", "Eletrônicos", "119,00", 6, 5),
    ("Livro: Dom Casmurro", "Romance clássico de Machado de Assis. Edição de bolso, 256 páginas.", "Livros", "29,90", 15, 0),
    ("Caderno de anotações A5", "Caderno com 120 folhas pautadas e capa dura, com marcador de página.", "Livros", "22,00", 60, 0),
    ("Tapete de yoga antiderrapante", "Tapete de 6 mm em EVA com superfície antiderrapante e alça de transporte.", "Esportes", "74,90", 14, 10),
    ("Quebra-cabeça 500 peças", "Paisagem de montanhas, 500 peças em papelão resistente.", "Brinquedos", "38,00", 18, 0),
]


def popular_se_vazio():
    with banco.trava_global(banco.CHAVE_TRAVA_DEMO):  # vários workers (gunicorn) não semeiam ao mesmo tempo
        return _popular()


def _popular():
    if banco.um("SELECT COUNT(*) AS n FROM usuarios")["n"]:
        return False
    loja = contas.cadastrar("Casa Aconchego", "vendedor@cherish.demo", "+55 (85) 98888-0001", "vendedor", SENHA,
                            "Avenida Dom Luís, Aldeota, Fortaleza - CE")
    contas.cadastrar("Maria Compradora", "comprador@cherish.demo", "+55 (85) 98888-0002", "comum", SENHA,
                     "Rua Silva Jatahy, Meireles, Fortaleza - CE")
    for nome, desc, cat, preco, est, promo in _PRODUTOS:
        produtos.cadastrar(loja, {"nome": nome, "descricao": desc, "categoria": cat, "preco": preco,
                                  "estoque": est, "promocao": promo}, "nota_fiscal_fabricante", "NF-DEMO-0001")
    return True
