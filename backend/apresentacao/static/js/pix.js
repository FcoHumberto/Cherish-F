/* PIX: contagem regressiva de 10 min, consulta do status e mensagem de sucesso (RF21.2/RF21.3). */
(function () {
  'use strict';
  var janela = document.getElementById('pix-janela'), contagem = document.getElementById('contagem');
  var restante = parseInt(janela.dataset.restante, 10), encerrado = false;
  function fmt(s) { var m = Math.floor(s / 60), r = s % 60; return (m < 10 ? '0' : '') + m + ':' + (r < 10 ? '0' : '') + r; }
  function sucesso() {
    encerrado = true;
    document.getElementById('pix-aguardando').hidden = true;
    document.getElementById('pix-sucesso').hidden = false;
  }
  function expirou() { encerrado = true; window.location.href = janela.dataset.carrinho; }   // fecha a janela e devolve os itens
  function consultar() {
    if (encerrado) return;
    fetch(janela.dataset.statusUrl, { credentials: 'same-origin' })
      .then(function (r) { return r.json(); })
      .then(function (d) {
        if (d.status === 'aprovado') sucesso();
        else if (d.status === 'expirado' || d.status === 'recusado') expirou();
        else restante = d.restante_segundos;
      }).catch(function () {});
  }
  contagem.textContent = fmt(restante);
  setInterval(function () {
    if (encerrado) return;
    restante = Math.max(0, restante - 1);
    contagem.textContent = fmt(restante);
    if (restante === 0) consultar();
  }, 1000);
  setInterval(consultar, 3000);
  var copiar = document.getElementById('copiar');
  copiar.addEventListener('click', function () {
    var t = document.getElementById('pix-codigo'); t.select();
    (navigator.clipboard ? navigator.clipboard.writeText(t.value) : Promise.resolve(document.execCommand('copy')))
      .then(function () { copiar.textContent = 'Copiado!'; });
  });
})();
