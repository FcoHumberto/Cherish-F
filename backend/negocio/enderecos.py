"""Sugestões de endereço enquanto o usuário digita (RF19). Catálogo estático de demonstração."""
from backend.negocio import validacoes

_CATALOGO = [
    "Avenida Beira Mar, Meireles, Fortaleza - CE", "Rua Silva Jatahy, Meireles, Fortaleza - CE",
    "Avenida Dom Luís, Aldeota, Fortaleza - CE", "Rua Ana Bilhar, Meireles, Fortaleza - CE",
    "Avenida Washington Soares, Edson Queiroz, Fortaleza - CE", "Rua Barão de Studart, Aldeota, Fortaleza - CE",
    "Avenida Santos Dumont, Aldeota, Fortaleza - CE", "Rua Carlos Vasconcelos, Aldeota, Fortaleza - CE",
    "Avenida da Universidade, Benfica, Fortaleza - CE", "Rua Padre Valdevino, Joaquim Távora, Fortaleza - CE",
    "Avenida Paulista, Bela Vista, São Paulo - SP", "Rua Augusta, Consolação, São Paulo - SP",
    "Rua Oscar Freire, Jardins, São Paulo - SP", "Avenida Atlântica, Copacabana, Rio de Janeiro - RJ",
    "Rua Visconde de Pirajá, Ipanema, Rio de Janeiro - RJ", "Avenida Afonso Pena, Centro, Belo Horizonte - MG",
    "Rua da Bahia, Savassi, Belo Horizonte - MG", "Avenida Boa Viagem, Boa Viagem, Recife - PE",
    "Rua do Bom Jesus, Recife Antigo, Recife - PE", "Avenida Sete de Setembro, Centro, Salvador - BA",
    "Rua Chile, Pelourinho, Salvador - BA", "Avenida Brasil, Centro, Curitiba - PR",
    "Rua XV de Novembro, Centro, Curitiba - PR", "Avenida Borges de Medeiros, Praia de Belas, Porto Alegre - RS",
    "Eixo Monumental, Asa Sul, Brasília - DF", "Avenida Djalma Batista, Chapada, Manaus - AM",
]


def sugerir(consulta, limite=6):
    q = validacoes.sem_acentos(consulta).strip()
    if len(q) < 2:
        return []
    return [e for e in _CATALOGO if all(p in validacoes.sem_acentos(e) for p in q.split())][:limite]


def partes(endereco):
    """Extrai (bairro, cidade, estado) de 'Rua, Bairro, Cidade - UF' para o rastreio."""
    try:
        resto, uf = endereco.rsplit(" - ", 1)
        itens = [p.strip() for p in resto.split(",")]
        return itens[-2] if len(itens) >= 3 else "Centro", itens[-1], uf.strip()[:2].upper()
    except ValueError:
        return "Centro", "Fortaleza", "CE"
