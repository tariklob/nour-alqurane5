/* Voix du professeur : lecture (tous) et enregistrement (professeur). Les enregistrements sont stockés en base (/api/jarr/audio). */
(function () {
  var C = window.VOIX_CFG || {}, API = '/api/jarr', REC = {}, MR = null, MRK = null, A = null;
  var url = function (k, v) { return API + '/audio?k=' + encodeURIComponent(k) + '&v=' + v; };
  var ready = fetch(API + '/data', { credentials: 'same-origin' }).then(function (r) { return r.json(); }).then(function (d) {
    (d.audio || []).forEach(function (a) { REC[a.k] = url(a.k, a.v); });
  }).catch(function () {});
  function toast(m) {
    var t = document.getElementById('voix-toast');
    if (!t) { t = document.createElement('div'); t.id = 'voix-toast'; t.style.cssText = 'position:fixed;left:50%;bottom:24px;transform:translateX(-50%);background:#000c;color:#fff;border-radius:14px;padding:10px 18px;font:700 16px system-ui;z-index:99999;max-width:90%;text-align:center'; document.body.appendChild(t); }
    t.textContent = m; t.style.display = 'block'; clearTimeout(t._t); t._t = setTimeout(function () { t.style.display = 'none'; }, 2200);
  }
  function post(path, body) {
    return fetch(API + path, { method: 'POST', credentials: 'same-origin', headers: { 'X-CSRF-Token': C.csrf, 'Content-Type': 'application/json' }, body: JSON.stringify(body) }).then(function (r) { return r.ok ? r.json() : Promise.reject(r); });
  }
  var V = {
    ready: ready, teacher: !!C.teacher,
    has: function (t) { return !!REC[t]; },
    keys: function () { return Object.keys(REC); },
    url: function (t) { return REC[t]; },
    recording: function (t) { return MRK === t; },
    play: function (t) {
      if (!REC[t]) return false;
      try {
        try { speechSynthesis.cancel(); } catch (e) {}
        if (A) A.pause();
        A = new Audio(REC[t]);
        A.onerror = function () { delete REC[t]; };
        var p = A.play(); if (p && p.catch) p.catch(function () {});
        return true;
      } catch (e) { return false; }
    },
    toggle: function (t, cb) {
      cb = cb || function () {};
      if (MR && MRK === t) { MR.stop(); return; }
      if (MR) MR.stop();
      try { speechSynthesis.cancel(); } catch (e) {}
      if (!navigator.mediaDevices || !window.MediaRecorder) { toast('Enregistrement impossible sur ce navigateur'); return; }
      navigator.mediaDevices.getUserMedia({ audio: true }).then(function (st) {
        var ch = [], mr = new MediaRecorder(st); MR = mr; MRK = t;
        mr.ondataavailable = function (e) { ch.push(e.data); };
        mr.onstop = function () {
          st.getTracks().forEach(function (x) { x.stop(); });
          var bl = new Blob(ch, { type: mr.mimeType || 'audio/webm' }), f = new FormData();
          f.append('k', t); f.append('file', bl, 'voix'); toast('Envoi de ta voix…');
          fetch(API + '/audio', { method: 'POST', credentials: 'same-origin', headers: { 'X-CSRF-Token': C.csrf }, body: f })
            .then(function (r) { return r.ok ? r.json() : Promise.reject(r); })
            .then(function (j) { REC[t] = url(t, j.v); MR = null; MRK = null; cb(); toast('Voix enregistrée pour tous les élèves ✓'); })
            .catch(function () { MR = null; MRK = null; cb(); toast('Échec de l’envoi : vérifie ta connexion'); });
        };
        mr.start(); cb();
        setTimeout(function () { if (MR === mr) mr.stop(); }, 7000);
      }).catch(function () { MR = null; MRK = null; cb(); toast('Micro indisponible : autorise le micro dans le navigateur'); });
    },
    del: function (t, cb) {
      post('/audio/delete', { k: t }).then(function () { delete REC[t]; (cb || function () {})(); }).catch(function () { toast('Échec : réessaie'); });
    }
  };
  window.VOIX = V;
})();
