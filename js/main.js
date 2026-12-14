// 批語開關：依版本顯示或隱藏批語，設定存於 localStorage
(function () {
  var KEY = 'redchamber-hidden';
  var hidden;
  try { hidden = JSON.parse(localStorage.getItem(KEY) || '[]'); } catch (e) { hidden = []; }

  var boxes = document.querySelectorAll('.toggles input[data-ed]');
  var comments = document.querySelectorAll('.c[data-eds]');

  function apply() {
    var off = {};
    hidden.forEach(function (k) { off[k] = true; });
    // 多本共有的批語：只要有一本開著就顯示
    for (var i = 0; i < comments.length; i++) {
      var eds = comments[i].getAttribute('data-eds').split(' ');
      var show = eds.some(function (e) { return !off[e]; });
      comments[i].classList.toggle('off', !show);
    }
    document.body.classList.toggle('hide-note', !!off.note);
    boxes.forEach(function (b) { b.checked = !off[b.getAttribute('data-ed')]; });
  }

  function save() {
    try { localStorage.setItem(KEY, JSON.stringify(hidden)); } catch (e) {}
  }

  boxes.forEach(function (b) {
    b.addEventListener('change', function () {
      var k = b.getAttribute('data-ed');
      hidden = hidden.filter(function (x) { return x !== k; });
      if (!b.checked) hidden.push(k);
      save(); apply();
    });
  });

  document.querySelectorAll('.tg-all').forEach(function (btn) {
    btn.addEventListener('click', function () {
      hidden = btn.getAttribute('data-all') === '1' ? [] :
        Array.prototype.map.call(boxes, function (b) { return b.getAttribute('data-ed'); });
      save(); apply();
    });
  });

  apply();
})();
