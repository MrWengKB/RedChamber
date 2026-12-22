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

// 目錄彈窗：點「目錄」彈出回目清單，可直接跳到任一回
(function () {
  if (!window.TOC) return;
  var root = document.body.getAttribute('data-root') || '';
  var here = location.pathname.replace(/\/+$/, '/index.html');
  var pop = null;

  function build() {
    pop = document.createElement('div');
    pop.className = 'toc-pop';
    pop.setAttribute('role', 'dialog');
    pop.setAttribute('aria-label', '目錄');
    var html = '<div class="toc-panel"><div class="toc-head"><span>目錄</span>' +
      '<button type="button" class="toc-close" aria-label="關閉">×</button></div><ol class="toc-list">';
    window.TOC.forEach(function (it) {
      if (it[0] === 'extras') {
        html += '<li class="toc-extras">' + it[1].map(function (x) {
          var on = here.slice(-x[0].length) === x[0] ? ' class="cur"' : '';
          return '<a' + on + ' href="' + root + x[0] + '">' + x[1] + '</a>';
        }).join('') + '</li>';
        return;
      }
      if (it[0] === 'appendix') {
        html += '<li class="toc-sec">' + it[1] + '</li>';
        return;
      }
      var cur = here.slice(-it[0].length) === it[0] ? ' class="cur"' : '';
      html += '<li' + cur + '><a href="' + root + it[0] + '"><span class="hui">' + it[1] +
        '</span><span class="ht">' + it[2].split(/[\s\u3000]+/).filter(Boolean).map(function (x) {
          return '<span class="ln">' + x + '</span>';
        }).join('') + '</span></a></li>';
    });
    html += '</ol></div>';
    pop.innerHTML = html;
    document.body.appendChild(pop);
    pop.addEventListener('click', function (e) {
      if (e.target === pop || e.target.classList.contains('toc-close')) close();
    });
  }

  function open(e) {
    e.preventDefault();
    if (!pop) build();
    pop.classList.add('show');
    document.documentElement.classList.add('toc-lock');
    var cur = pop.querySelector('li.cur');
    if (cur) cur.scrollIntoView({ block: 'center' });
  }

  function close() {
    if (!pop) return;
    pop.classList.remove('show');
    document.documentElement.classList.remove('toc-lock');
  }

  document.querySelectorAll('.toc-open').forEach(function (a) { a.addEventListener('click', open); });
  document.addEventListener('keydown', function (e) { if (e.key === 'Escape') close(); });
})();

// 翻頁列停在頂端時加底色
(function () {
  var bar = document.querySelector('.bar');
  var sentinel = document.querySelector('.bar-sentinel');
  if (!bar || !sentinel || !('IntersectionObserver' in window)) return;
  new IntersectionObserver(function (es) {
    bar.classList.toggle('stuck', !es[0].isIntersecting);
  }).observe(sentinel);
})();

// 「批語 ▾」下拉開關
(function () {
  var wrap = document.querySelector('.tg-wrap');
  if (!wrap) return;
  var btn = wrap.querySelector('.tg-open');
  function set(open) { wrap.classList.toggle('open', open); btn.setAttribute('aria-expanded', open); }
  btn.addEventListener('click', function (e) { e.stopPropagation(); set(!wrap.classList.contains('open')); });
  document.addEventListener('click', function (e) { if (!wrap.contains(e.target)) set(false); });
  document.addEventListener('keydown', function (e) { if (e.key === 'Escape') set(false); });
})();
