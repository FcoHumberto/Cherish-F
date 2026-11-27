/* Tela de pagamento: campos conforme a forma escolhida; botão bloqueado até tudo preenchido (RF21). */
(function () {
  'use strict';
  var form = document.getElementById('form-pagamento'), botao = document.getElementById('btn-pagar');
  var blocoCartao = document.getElementById('bloco-cartao');
  var camposCartao = ['cartao_numero', 'nome_cartao', 'validade', 'cvv'];
  function forma() { return form.querySelector('input[name=forma]:checked').value; }
  function atualizar() {
    var cartao = forma() === 'cartao';
    blocoCartao.hidden = !cartao;
    botao.textContent = cartao ? 'Realizar pagamento' : 'Prosseguir para o pagamento';
    var ids = ['cpf'].concat(cartao ? camposCartao : []);
    var ok = ids.every(function (id) {
      var v = document.getElementById(id).value.trim();
      if (id === 'cpf') return v.replace(/\D/g, '').length === 11;
      if (id === 'cartao_numero') return v.replace(/\D/g, '').length >= 13;
      if (id === 'validade') return /^\d{2}\/\d{2}$/.test(v);
      if (id === 'cvv') return /^\d{3,4}$/.test(v);
      return v.length >= 3;
    });
    botao.disabled = !ok;
  }
  form.addEventListener('input', atualizar);
  form.addEventListener('change', atualizar);
  form.addEventListener('submit', function (e) { if (botao.disabled) e.preventDefault(); });
  atualizar();
})();
