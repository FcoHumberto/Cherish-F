"""Erros de negócio, mapeados para códigos HTTP pela camada de Apresentação."""


class ErroNegocio(Exception):
    status = 400

    def __init__(self, mensagem, campos=None):
        super().__init__(mensagem)
        self.mensagem = mensagem
        self.campos = campos or {}


class DadosInvalidos(ErroNegocio):
    status = 422


class NaoAutenticado(ErroNegocio):
    status = 401


class SemPermissao(ErroNegocio):
    status = 403


class NaoEncontrado(ErroNegocio):
    status = 404


class Conflito(ErroNegocio):
    status = 409


class EstoqueInsuficiente(Conflito):
    pass


class PagamentoRecusado(ErroNegocio):
    status = 402
