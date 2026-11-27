/* Cherish — comportamentos comuns: tema, máscaras, confirmações e sugestões de endereço. */
(function () {
  'use strict';
  var raiz = document.documentElement;

  // ---- Tema claro (padrão) / noturno (RF36) ----
  var botao = document.getElementById('tema-botao'), icone = document.getElementById('tema-icone');
  function atualizarIcone() {
    if (!icone) return;
    icone.src = raiz.dataset.tema === 'escuro' ? icone.dataset.escuro : icone.dataset.claro;
  }
  atualizarIcone();
  if (botao) botao.addEventListener('click', function () {
    raiz.dataset.tema = raiz.dataset.tema === 'escuro' ? 'claro' : 'escuro';
    try { localStorage.setItem('cherish_tema', raiz.dataset.tema); } catch (e) {}
    atualizarIcone();
  });

  // ---- Máscaras ----
  function digitos(v) { return (v || '').replace(/\D/g, ''); }
  var mascaras = {
    telefone: function (v) {           // +XX (XX) XXXXX-XXXX (RF01.1)
      var d = digitos(v).slice(0, 13), s = '';
      if (d.length) s = '+' + d.slice(0, 2);
      if (d.length > 2) s += ' (' + d.slice(2, 4);
      if (d.length >= 4) s += ')';
      if (d.length > 4) s += ' ' + d.slice(4, 9);
      if (d.length > 9) s += '-' + d.slice(9, 13);
      return s;
    },
    cpf: function (v) {                // XXX.XXX.XXX-XX, só números (RF21.1)
      var d = digitos(v).slice(0, 11);
      return d.replace(/^(\d{3})(\d)/, '$1.$2').replace(/^(\d{3})\.(\d{3})(\d)/, '$1.$2.$3').replace(/\.(\d{3})(\d)/, '.$1-$2');
    },
    cartao: function (v) { return digitos(v).slice(0, 19).replace(/(\d{4})(?=\d)/g, '$1 '); },
    validade: function (v) { var d = digitos(v).slice(0, 4); return d.length > 2 ? d.slice(0, 2) + '/' + d.slice(2) : d; }
  };
  document.querySelectorAll('[data-mascara]').forEach(function (el) {
    var f = mascaras[el.dataset.mascara];
    if (!f) return;
    el.addEventListener('input', function () { el.value = f(el.value); });
    if (el.value) el.value = f(el.value);
  });

  // ---- Confirmação antes de aplicar alterações (RF07) ----
  var modal = document.getElementById('modal-confirmar'), pendente = null;
  function fechar() { modal.hidden = true; pendente = null; }
  document.querySelectorAll('form[data-confirmar]').forEach(function (form) {
    form.addEventListener('submit', function (ev) {
      if (form.dataset.confirmado === '1') return;
      ev.preventDefault();
      pendente = form;
      document.getElementById('modal-texto').textContent = form.dataset.confirmar;
      modal.hidden = false;
      document.getElementById('modal-ok').focus();
    });
  });
  if (modal) {
    document.getElementById('modal-cancelar').addEventListener('click', fechar);
    document.getElementById('modal-ok').addEventListener('click', function () {
      if (!pendente) return;
      var f = pendente, c = f.querySelector('input[name=confirmar]');
      if (c) c.value = '1';
      f.dataset.confirmado = '1';
      modal.hidden = true;
      f.requestSubmit ? f.requestSubmit() : f.submit();
    });
    document.addEventListener('keydown', function (e) { if (e.key === 'Escape' && !modal.hidden) fechar(); });
  }

  // ---- Galeria de miniaturas ----
  var principal = document.getElementById('foto-principal');
  document.querySelectorAll('.mini').forEach(function (b) {
    b.addEventListener('click', function () { principal.src = b.dataset.src; });
  });

  // ---- Sugestões de endereço (RF19) ----
  var campo = document.getElementById('endereco'), lista = document.getElementById('lista-sugestoes');
  if (campo && lista && campo.dataset.sugestoes) {
    var timer;
    function escolher(txt) { campo.value = txt; lista.hidden = true; }
    document.querySelectorAll('.opcao-end').forEach(function (b) {
      b.addEventListener('click', function () { escolher(b.dataset.endereco); });
    });
    campo.addEventListener('input', function () {
      clearTimeout(timer);
      timer = setTimeout(function () {
        if (campo.value.trim().length < 2) { lista.hidden = true; return; }
        fetch(campo.dataset.sugestoes + '?q=' + encodeURIComponent(campo.value)).then(function (r) { return r.json(); }).then(function (itens) {
          lista.innerHTML = '';
          itens.forEach(function (t) {
            var li = document.createElement('li');
            li.setAttribute('role', 'option');
            li.textContent = t;
            li.addEventListener('click', function () { escolher(t); });
            lista.appendChild(li);
          });
          lista.hidden = !itens.length;
        }).catch(function () { lista.hidden = true; });
      }, 200);
    });
    document.addEventListener('click', function (e) { if (!lista.contains(e.target) && e.target !== campo) lista.hidden = true; });
  }
})();
