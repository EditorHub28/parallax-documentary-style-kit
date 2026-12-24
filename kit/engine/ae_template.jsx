// Built by export_ae.py. File > Scripts > Run Script File. Install the fonts in ./fonts first.
(function () {
  var D = /*DATA*/null;
  var here = File($.fileName).parent, log = [], items = {};
  function ease(p, i, a, b, spatial) { // a: this key, b: next key. bezier -> AE speed + influence
    var n = spatial ? 1 : (a[1] instanceof Array ? a[1].length : 1), dt = b[0] - a[0], O = [], I = [], x1 = Math.max(b[3], .1), x2 = Math.min(b[5], .999), so = b[4] / x1, si = (1 - b[6]) / (1 - x2), d, k, j;
    for (k = 0; k < n; k++) {
      if (spatial) { d = 0; for (j = 0; j < a[1].length; j++) d += Math.pow(b[1][j] - a[1][j], 2); d = Math.sqrt(d); } else d = n > 1 ? b[1][k] - a[1][k] : (b[1] instanceof Array ? b[1][0] - a[1][0] : b[1] - a[1]);
      O.push(new KeyframeEase(so * d / dt, Math.min(100, x1 * 100))); I.push(new KeyframeEase(si * d / dt, Math.max(.1, Math.min(100, (1 - x2) * 100))));
    }
    return [O, I];
  }
  function set(p, v, spatial, conv) {
    conv = conv || function (x) { return x; };
    if (!(v && v.k)) { p.setValue(conv(v)); return; }
    var K = v.k, i, n = K.length, k = [], io, L = KeyframeInterpolationType.LINEAR, B = KeyframeInterpolationType.BEZIER, H = KeyframeInterpolationType.HOLD;
    for (i = 0; i < n; i++) { k.push([K[i][0], conv(K[i][1])].concat(K[i].slice(2))); p.setValueAtTime(k[i][0], k[i][1]); }
    var ei = [], eo = [];
    for (i = 0; i < n - 1; i++) if (k[i + 1][2] == 'B') { io = ease(p, i, k[i], k[i + 1], spatial); eo[i] = io[0]; ei[i + 1] = io[1]; }
    for (i = 0; i < n; i++) {
      var a = p.nearestKeyIndex(k[i][0]), dim = spatial ? 1 : (k[i][1] instanceof Array ? k[i][1].length : 1), flat = [], j; for (j = 0; j < dim; j++) flat.push(new KeyframeEase(0, 33.33));
      if (spatial) { p.setSpatialAutoBezierAtKey(a, false); p.setSpatialContinuousAtKey(a, false); p.setSpatialTangentsAtKey(a, k[i][1].length == 3 ? [0, 0, 0] : [0, 0], k[i][1].length == 3 ? [0, 0, 0] : [0, 0]); }
      if (ei[i] || eo[i]) p.setTemporalEaseAtKey(a, ei[i] || flat, eo[i] || flat);
      p.setInterpolationTypeAtKey(a, ei[i] ? B : L, i < n - 1 && k[i + 1][2] == 'H' ? H : eo[i] ? B : L);
    }
  }
  function slider(l, name, v) { var e = l.property('ADBE Effect Parade').addProperty('ADBE Slider Control'); e.name = name; set(l.property('ADBE Effect Parade').property(name).property(1), v); }
  function fx(n) { return "effect('" + n + "')(1)"; }
  function file(n, fps) {
    if (items[n]) return items[n]; var o = new ImportOptions(File(here.fsName + '/assets/' + n)); if (fps) o.sequence = true; var f = app.project.importFile(o); if (fps) { f.mainSource.conformFrameRate = fps; f.mainSource.loop = 20; } return items[n] = f;
  }
  function add(c, q, t0) {
    var l, T, e, i, three = !q.hud;
    if (q.ty == 'text') {
      l = c.layers.addText(q.text); var s = l.property('ADBE Text Properties').property('ADBE Text Document'), d = s.value; d.resetCharStyle(); d.font = q.font; d.fontSize = q.size; d.fillColor = q.color; d.applyFill = true; d.applyStroke = false; d.tracking = q.track; d.justification = ParagraphJustification.CENTER_JUSTIFY; s.setValue(d);
      if (q.shade) { e = l.property('ADBE Effect Parade').addProperty('ADBE Drop Shadow'); e.property(2).setValue(180); e.property(4).setValue(0); e.property(5).setValue(24); }
      if (q.box) log.push('label box behind "' + q.text + '": add by hand');
    } else if (q.ty == 'draw') {
      l = c.layers.addShape(); var g = l.property('ADBE Root Vectors Group').addProperty('ADBE Vector Group').property('ADBE Vectors Group'), sh = new Shape(), h = g.addProperty('ADBE Vector Shape - Group'); sh.vertices = q.path; sh.closed = false; h.property('ADBE Vector Shape').setValue(sh);
      var tr = g.addProperty('ADBE Vector Filter - Trim'); set(tr.property('ADBE Vector Trim End'), q.prog); var st = g.addProperty('ADBE Vector Graphic - Stroke'); st.property('ADBE Vector Stroke Color').setValue(q.color); st.property('ADBE Vector Stroke Width').setValue(q.width); st.property('ADBE Vector Stroke Line Cap').setValue(2);
    } else l = c.layers.add(file(q.src, q.seq));
    l.name = q.name; l.threeDLayer = three; l.motionBlur = q.mb; T = l.property('ADBE Transform Group'); l.startTime = 0; l.inPoint = q.i; l.outPoint = Math.max(q.i + 1 / D.fps, q.o);
    var cut = function (v) { return three ? v : [v[0], v[1]]; }; T.property('ADBE Anchor Point').setValue(cut(q.anc)); set(T.property('ADBE Position'), q.pos, true, cut);
    set(T.property('ADBE Scale'), q.scale, false, function (x) { var a = q.flip ? -x : x, b = q.sfix || x; return three ? [a, b, 100] : [a, b]; }); set(T.property('ADBE Opacity'), q.op);
    if (three) for (i = 0; i < 3; i++) (function (i) { var p = T.property(['ADBE Rotate X', 'ADBE Rotate Y', 'ADBE Rotate Z'][i]); set(p, q.rot, false, function (r) { return r[i]; }); if (q.spin) p.expression = 'value+' + q.spin[i] + '*(time-' + q.i + ')'; })(i);
    else set(T.property('ADBE Rotate Z'), q.rot, false, function (r) { return r[2]; });
    var ox = {}, any = false; for (i in q.off) { slider(l, i, q.off[i]); ox[i] = fx(i); any = true; }
    if (any || q.swx) { var X = (ox.dx || '0') + (q.swx ? '+' + q.swx[0] : ''), Y = (ox.dy || '0') + (q.swx ? '+' + q.swx[1] : ''); T.property('ADBE Position').expression = 'T=time+' + t0 + ';value+[' + X + ',' + Y + (three ? ',' + (ox.dz || '0') : '') + ']'; }
    if (q.flk) T.property('ADBE Opacity').expression = 'T=time+' + t0 + ';value*(' + q.flk + ')';
    if (q.blur && (q.blur.k || q.blur > 0)) { e = l.property('ADBE Effect Parade').addProperty('ADBE Gaussian Blur 2'); set(e.property(1), q.blur, false, function (x) { return x * 2; }); }
    l.blendingMode = { add: BlendingMode.ADD, screen: BlendingMode.SCREEN, multiply: BlendingMode.MULTIPLY }[q.blend] || BlendingMode.NORMAL; return l;
  }
  function safe(c, q, t0) { try { add(c, q, t0); } catch (e) { log.push(c.name + ' / ' + q.name + ': ' + e.toString()); } }
  app.beginUndoGroup('Parallax build');
  var M = app.project.items.addComp('MASTER', D.w, D.h, 1, D.dur, D.fps), i, j;
  for (i = 0; i < D.scenes.length; i++) {
    var S = D.scenes[i], c = app.project.items.addComp(S.name, D.w, D.h, 1, S.dur, D.fps); c.motionBlur = true; c.shutterAngle = 180; c.shutterPhase = -90;
    for (j = 0; j < S.layers.length; j++) safe(c, S.layers[j], S.t0);
    var n = c.layers.addNull(S.dur); n.name = 'CAMERA CTRL'; n.threeDLayer = true; n.property('ADBE Transform Group').property('ADBE Anchor Point').setValue([0, 0, 0]); var P = n.property('ADBE Transform Group'), C = S.cam, o = { dx: '0', dy: '0', dz: '0' }, a;
    set(P.property('ADBE Position'), C.pos, true); for (a in C.off) { slider(n, a, C.off[a]); o[a] = fx(a); } slider(n, 'shake', C.shake);
    var t = 'T=time+' + S.t0 + ';k=' + fx('shake') + ';'; P.property('ADBE Position').expression = t + 'value+[' + o.dx + '+' + C.hx[0] + '+k*' + C.sx[0] + ',' + o.dy + '+' + C.hx[1] + '+k*' + C.sx[1] + ',' + o.dz + ']';
    for (j = 0; j < 3; j++) (function (j) { var p = P.property(['ADBE Rotate X', 'ADBE Rotate Y', 'ADBE Rotate Z'][j]); set(p, C.rot, false, function (r) { return r[j]; }); p.expression = t + 'value+' + C.hr[j] + (j == 2 ? '+k*' + C.sr : ''); })(j);
    var cam = c.layers.addCamera('50mm', [D.w / 2, D.h / 2]); cam.autoOrient = AutoOrientType.NO_AUTO_ORIENT; cam.parent = n; cam.property('ADBE Transform Group').property('ADBE Position').setValue([0, 0, 0]); var O = cam.property('ADBE Camera Options Group'); O.property('ADBE Camera Zoom').setValue(D.zoom);
    if (C.ap > 0) { O.property('ADBE Camera Depth of Field').setValue(1); O.property('ADBE Camera Aperture').setValue(C.ap * 2.5); slider(n, 'focus z', C.focus); O.property('ADBE Camera Focus Distance').expression = "l=thisComp.layer('CAMERA CTRL');Math.max(1,l.effect('focus z')(1)-l.transform.position[2])"; }
    var m = M.layers.add(c); m.startTime = S.t0;
  }
  for (j = 0; j < D.overlay.length; j++) safe(M, D.overlay[j], 0);
  app.endUndoGroup();
  alert('Built ' + D.scenes.length + ' scenes.\nNot carried over: ' + D.skipped.join(', ') + (log.length ? '\n\nCheck:\n' + log.slice(0, 20).join('\n') : ''));
  $.global.PARALLAX_LOG = log;
})();
