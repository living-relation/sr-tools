// Cropped, broken and broken-out views (ADR-382, SOLIDWORKS Crop View, Break View and Broken-out Section). Crop: draw a circle, a rectangle or a shape
// around what the view shows. Break: click where the length taken out starts and where it ends. Both are dragged, changed
// and removed on the sheet. Broken-out: draw a shape, then click how deep the cut goes in another view, or type it. The engine keeps them in the model's own size and draws the view; this page shows the preview.
'use strict';

var cutTool = null;    // {what: 'crop' | 'break' | 'out', view, shape, axis, pts, at, down; out: change that one, args: its shape once drawn, snap}
var selCut = null;     // {view, part: 'crop', a break's set or a broken-out section's id}: clicked on the sheet, for Delete
var CUT_SHAPES = {circle: 'Click the middle, then how far the circle reaches.',
                  rect: 'Click one corner, then the opposite one.',
                  curve: 'Click points around it. Double-click or Enter closes the curve.',
                  lines: 'Click its corners. Double-click or Enter closes the shape.'};

function cutRow(id) { return (scene.views.views || []).filter(function (v) { return v.id === id; })[0] || {}; }

function cutsOf(id) { return cutRow(id).cuts || {breaks: []}; }

function cutNo(id, what) { return (cutRow(id).no_cut || {})[what]; }

// ---- the tools ----
function cutStart(what) {
  if (sd) sdStop();
  if (sec) secStop();
  if (det) detStop();
  if (bc) bcStop();
  if (noteTool) noteStop();
  if (exDraw) exStopDraw();
  if (balMode) balStop();
  if (revTool) revStop();
  if (cutTool) cutStop();
  cutTool = {what: what, view: scene.selected_view, shape: $(what === 'out' ? 'out-shape' : 'crop-shape').value, axis: $('break-axis').value, pts: [], at: null};
  $('sheet').querySelector('svg').classList.add('sec-on');
  $(what + '-tool').classList.add('on');
  $(what + '-draw').classList.add('on');
  cutSay();
}

function cutSay() {
  if (cutTool.args) { say('Click how deep the cut goes in another view, such as the middle of a hole, or type the depth in Properties.'); return; }
  say(cutTool.what !== 'break' ? CUT_SHAPES[cutTool.shape] + ' Esc cancels.' :
      cutTool.pts.length ? 'Click where the break ends.' : 'Click where the break starts. What is between the two clicks is left out.');
}

function cutStop() {
  cutTool = null;
  var svg = $('sheet').querySelector('svg');
  if (svg) svg.classList.remove('sec-on');
  document.querySelectorAll('#cut-g').forEach(function (g) { g.remove(); });
  ['crop-tool', 'crop-draw', 'break-tool', 'break-draw', 'out-tool', 'out-draw', 'out-pick'].forEach(function (id) { $(id).classList.remove('on'); });
  if (scene.selected_view) cutTools(frameById(scene.selected_view));
}

// The same closed curve through the points as the engine draws.
function cutCurve(pts) {
  var out = [], n = pts.length;
  if (n < 3) return pts;
  pts.forEach(function (_p, i) {
    var q = [-1, 0, 1, 2].map(function (d) { return pts[(i + d + n) % n]; });
    for (var s = 0; s < 12; s++) {
      var t = s / 12;
      out.push([0, 1].map(function (c) {
        var a = q[0][c], b = q[1][c], g = q[2][c], d = q[3][c];
        return 0.5 * (2 * b + (g - a) * t + (2 * a - 5 * b + 4 * g - d) * t * t + (3 * b - a - 3 * g + d) * t * t * t);
      }));
    }
  });
  return out;
}

function cutPoly(pts, cls, parent, open) {
  var H = scene.sheet.height;
  return secSvg(open ? 'polyline' : 'polygon', {'class': cls, points: pts.map(function (q) { return q[0] + ',' + (H - q[1]); }).join(' ')}, parent);
}

function cutRect(a, b) { return [[a[0], a[1]], [b[0], a[1]], [b[0], b[1]], [a[0], b[1]]]; }

function cutDraw() {
  var svg = $('sheet').querySelector('svg'), H = scene.sheet.height, c = cutTool, f = frameById(c.view);
  document.querySelectorAll('#cut-g').forEach(function (g) { g.remove(); });
  if (!svg || !f || !c.at) return;
  var g = secSvg('g', {id: 'cut-g'}, svg), first = c.pts[0];
  if (c.args) {
    if (c.args.points) cutPoly(c.args.smooth ? cutCurve(c.args.points) : c.args.points, 'cut-ghost', g);
    else if (c.args.r) secSvg('circle', {'class': 'cut-ghost', cx: c.args.cx, cy: H - c.args.cy, r: c.args.r}, g);
    if (c.snap) secSvg('circle', {'class': 'cut-dot', cx: c.snap.x, cy: H - c.snap.y, r: dotR(5)}, g);
    return;
  }
  if (c.what === 'break') {
    var k = c.axis === 'u' ? 0 : 1, from = first ? first[k] : c.at[k], to = c.at[k], lo = Math.min(from, to), hi = Math.max(from, to);
    secSvg('rect', Object.assign({'class': 'cut-ghost'}, k ? {x: f.x - 2, y: H - hi, width: f.w + 4, height: hi - lo} :
                                                             {x: lo, y: H - f.y - f.h - 2, width: hi - lo, height: f.h + 4}), g);
  } else if (first && c.shape === 'circle') {
    secSvg('circle', {'class': 'cut-ghost', cx: first[0], cy: H - first[1], r: Math.hypot(c.at[0] - first[0], c.at[1] - first[1])}, g);
  } else if (first && c.shape === 'rect') {
    cutPoly(cutRect(first, c.at), 'cut-ghost', g);
  } else if (first) {
    var pts = c.pts.concat([c.at]);
    cutPoly(c.shape === 'curve' ? cutCurve(pts) : pts, 'cut-ghost', g, pts.length < 3);
    c.pts.forEach(function (q) { secSvg('circle', {'class': 'cut-dot', cx: q[0], cy: H - q[1], r: dotR(4)}, g); });
  }
}

function cutAt(svg, e) { var p = sheetPt(svg, e); return [round4(p.x), round4(p.y)]; }

function cutMove(svg, e) {
  var c = cutTool;
  c.at = cutAt(svg, e);
  cutDraw();
  if (!c.args || c.asking) return;
  c.asking = true;                       // the depth is clicked on a hole's middle, a corner or an edge
  post('snap_at', {x: c.at[0], y: c.at[1]}).then(function (body) {
    var hit = body.result && body.result.hit;
    c.asking = false;
    c.snap = hit && body.result.view !== c.view ? {x: hit.x, y: hit.y, view: body.result.view} : null;
    if (cutTool === c) cutDraw();
  }).catch(function () { c.asking = false; });
}

function cutDepth(svg, e) {
  var c = cutTool, at = cutAt(svg, e), near = c.snap && Math.hypot(c.snap.x - at[0], c.snap.y - at[1]) < 3 ? c.snap : null, v = viewUnder({x: at[0], y: at[1]});
  if (!near && (!v || v.id === c.view)) { say('Click in another view that shows the depth, or type it in Properties.'); return; }
  cutDeep({to: near ? {view: near.view, x: near.x, y: near.y} : {view: v.id, x: at[0], y: at[1]}});
}

// The shape is drawn and the depth is known: cut it.
function cutDeep(how) {
  var args = Object.assign({}, cutTool.args, how);
  cutStop();
  say('Cutting the view from the model…');
  run('broken_out', args, function () { say('Broken-out section cut. Click its edge to change or remove it.'); });
}

function cutClick(svg, e) {
  if (cutTool.args) { cutDepth(svg, e); return; }
  var c = cutTool, at = cutAt(svg, e), last = c.pts[c.pts.length - 1], f = frameById(c.view);
  if (last && Math.hypot(at[0] - last[0], at[1] - last[1]) < 1) return;      // a double-click's second click
  if (c.what === 'break') {
    if (!c.pts.length && (at[0] < f.x || at[0] > f.x + f.w || at[1] < f.y || at[1] > f.y + f.h)) { say('Click on ' + esc(f.label) + ', the selected view.'); return; }
    c.pts.push(at);
    if (c.pts.length === 1) { cutSay(); c.at = at; cutDraw(); return; }
    var k = c.axis === 'u' ? 0 : 1, args = {id: c.view, axis: c.axis, from: c.pts[0][k], to: at[k], in_line: $('break-line-too').checked};
    cutStop();
    run('break_view', args, function (r) {
      say((r.views.length > 1 ? r.views.length + ' views broken' : 'View broken') + '. Drag a break line to take out more or less. Sizes stay the true ones.' + cutAway(r));
    });
    return;
  }
  c.pts.push(at);
  c.at = at;
  if (c.pts.length === 1) c.down = {x: e.clientX, y: e.clientY};
  if ((c.shape === 'circle' || c.shape === 'rect') && c.pts.length === 2) { cutFinish(); return; }
  cutDraw();
}

// Enter or a double-click closes a shape of points.
function cutFinish() {
  var c = cutTool, p = c.pts, args = {id: c.view};
  if (c.what === 'break' || c.args) return;
  if (c.shape === 'circle' || c.shape === 'rect') {
    if (p.length < 2) return;
    if (c.shape === 'circle') Object.assign(args, {cx: p[0][0], cy: p[0][1], r: round4(Math.hypot(p[1][0] - p[0][0], p[1][1] - p[0][1]))});
    else args.points = cutRect(p[0], p[1]);
  } else {
    if (p.length < 3) { say('Click three points or more.'); return; }
    args.points = p;
    args.smooth = c.shape === 'curve';
  }
  if (c.what === 'out') {
    c.args = args;
    c.at = c.at || [0, 0];
    c.down = null;
    showTab('props', true);
    cutTools(frameById(c.view));
    cutDraw();
    cutSay();
    return;
  }
  cutStop();
  run('crop_view', args, function (r) { say('View cropped. Click its edge to change or remove it.' + cutAway(r)); });
}

function cutAway(r) { return r.away ? ' ' + r.away + (r.away > 1 ? ' annotations are off the sheet until what they point at' : ' annotation is off the sheet until what it points at') + ' shows again.' : ''; }

// Pressing, dragging and letting go draws a circle or a rectangle in one go.
document.addEventListener('pointerup', function (e) {
  var svg = $('sheet').querySelector('svg'), from = cutTool && cutTool.down;
  if (!from) return;
  cutTool.down = null;
  if (svg && (cutTool.shape === 'circle' || cutTool.shape === 'rect') && Math.hypot(e.clientX - from.x, e.clientY - from.y) > 6) cutClick(svg, e);
});

// ---- the crop's edge and the break lines on the sheet: click, drag, Delete ----
function cutOverlay(svg) {
  var H = scene.sheet.height, g = svg.querySelector('#overlay') || svg;
  if (selCut && !cutHas(selCut)) selCut = null;
  (scene.frames || []).forEach(function (f) {
    var cuts = cutRow(f.id).cuts;
    if (!cuts) return;
    function on(part) { return selCut && selCut.view === f.id && selCut.part === part; }
    function hit(el, part, end, title) {
      el.setAttribute('data-cut', f.id);
      el.setAttribute('data-part', part);
      el.setAttribute('data-end', end);
      var t = document.createElementNS(NS, 'title');
      t.textContent = title;
      el.appendChild(t);
    }
    function shape(c, part, tip) {
      if (c.points) {
        var line = c.smooth ? cutCurve(c.points) : c.points;
        if (on(part)) cutPoly(line, 'cut-on', g);
        hit(cutPoly(line, 'cut-hit', g), part, 'all', tip);
        if (on(part)) c.points.forEach(function (q, i) { hit(secSvg('circle', {'class': 'cut-dot', cx: q[0], cy: H - q[1], r: dotR(5)}, g), part, i, 'Drag this point'); });
      } else {
        var ring = {cx: c.cx, cy: H - c.cy, r: c.r};
        if (on(part)) secSvg('circle', Object.assign({'class': 'cut-on'}, ring), g);
        hit(secSvg('circle', Object.assign({'class': 'cut-hit'}, ring), g), part, 'r', tip);
        if (on(part)) hit(secSvg('circle', {'class': 'cut-dot', cx: c.cx, cy: H - c.cy, r: dotR(5)}, g), part, 'all', 'Drag to move it');
      }
    }
    if (cuts.crop) shape(cuts.crop, 'crop', 'Crop: drag to change it, Delete removes it');
    (cuts.outs || []).forEach(function (o) { shape(o, o.id, 'Broken-out section: drag to change it, Delete removes it'); });
    cuts.breaks.forEach(function (b) {
      ['from', 'to'].forEach(function (end) {
        var at = cutLine(f, b.axis, b[end]);
        if (on(b.set)) secSvg('line', Object.assign({'class': 'cut-on'}, at), g);
        hit(secSvg('line', Object.assign({'class': 'cut-hit ' + b.axis}, at), g), b.set, end, 'Break line: drag it to take out more or less, Delete removes the break');
      });
    });
  });
}

// The drawn shape `part` of a view: its crop or a broken-out section. Nothing for a break.
function cutShape(id, part) {
  var cuts = cutsOf(id);
  return part === 'crop' ? cuts.crop : (cuts.outs || []).filter(function (o) { return o.id === part; })[0];
}

function cutHas(c) { return !!cutShape(c.view, c.part) || cutsOf(c.view).breaks.some(function (b) { return b.set === c.part; }); }

function cutLine(f, axis, at) {
  var H = scene.sheet.height;
  return axis === 'u' ? {x1: at, x2: at, y1: H - f.y + 2, y2: H - f.y - f.h - 2} : {x1: f.x - 2, x2: f.x + f.w + 2, y1: H - at, y2: H - at};
}

function cutDown(el, start) {
  return {mode: 'cut', view: el.getAttribute('data-cut'), part: el.getAttribute('data-part'), end: el.getAttribute('data-end'), start: start, last: start, moved: false};
}

// The drawn shape as it would be with the pointer at p (page mm, y down).
function cutMoved(d, p) {
  var c = cutShape(d.view, d.part), dx = p.x - d.start.x, dy = d.start.y - p.y, H = scene.sheet.height;
  if (!c.points) {
    return d.end === 'r' ? {cx: c.cx, cy: c.cy, r: round4(Math.hypot(p.x - c.cx, H - p.y - c.cy))} : {cx: round4(c.cx + dx), cy: round4(c.cy + dy), r: c.r};
  }
  return {smooth: c.smooth, points: c.points.map(function (q, i) {
    return d.end === 'all' || +d.end === i ? [round4(q[0] + dx), round4(q[1] + dy)] : q;
  })};
}

function cutGhost(d, p) {
  document.querySelectorAll('.cut-ghost').forEach(function (x) { x.remove(); });
  var svg = $('sheet').querySelector('svg');
  if (cutShape(d.view, d.part)) {
    var to = cutMoved(d, p);
    if (to.points) cutPoly(to.smooth ? cutCurve(to.points) : to.points, 'cut-ghost', svg);
    else secSvg('circle', {'class': 'cut-ghost', cx: to.cx, cy: scene.sheet.height - to.cy, r: to.r}, svg);
    return;
  }
  var b = cutsOf(d.view).breaks.filter(function (x) { return x.set === d.part; })[0];
  secSvg('line', Object.assign({'class': 'cut-ghost'}, cutLine(frameById(d.view), b.axis, b[d.end] + (b.axis === 'u' ? p.x - d.start.x : d.start.y - p.y))), svg);
}

function cutUp(d, p) {
  document.querySelectorAll('.cut-ghost').forEach(function (x) { x.remove(); });
  function pick() { pickOnly('view'); selCut = {view: d.view, part: d.part}; draw(); }
  if (!d.moved) {
    if (scene.selected_view === d.view) pick(); else run('select_view', {id: d.view}, pick);
    showTab('props', true);
    say(cutShape(d.view, d.part) ? 'Drag the edge or a dot to change ' + (d.part === 'crop' ? 'the crop' : 'the cut') + '. Delete removes it.' : 'Drag a break line to take out more or less. Delete removes the break.');
    return;
  }
  if (d.part === 'crop') { run('crop_view', Object.assign({id: d.view}, cutMoved(d, p)), pick); return; }
  if (cutShape(d.view, d.part)) { say('Cutting the view from the model…'); run('broken_out', Object.assign({id: d.view, out: d.part}, cutMoved(d, p)), pick); return; }
  var b = cutsOf(d.view).breaks.filter(function (x) { return x.set === d.part; })[0];
  var args = {id: d.view, set: d.part};
  args[d.end + '_by'] = round4(b.axis === 'u' ? p.x - d.start.x : d.start.y - p.y);
  run('break_view', args, pick);
}

// The broken-out section the panel is about: the one clicked, else the view's last.
function cutOut(id) {
  var outs = cutsOf(id).outs || [];
  return (selCut && selCut.view === id && cutShape(id, selCut.part)) && selCut.part !== 'crop' ? cutShape(id, selCut.part) : outs[outs.length - 1];
}

function cutRemove(what) {
  var id = scene.selected_view, set = cutsOf(id).breaks.some(function (b) { return selCut && selCut.view === id && b.set === selCut.part; }) ? selCut.part : null, out = cutOut(id);
  selCut = null;
  if (what === 'out') run('remove_broken_out', {id: id, out: out.id}, function () { say('Broken-out section removed. Undo puts it back.'); });
  else if (what === 'crop') run('uncrop_view', {id: id}, function () { say('Crop removed. Undo puts it back.'); });
  else run('unbreak_view', set ? {id: id, set: set} : {id: id}, function (r) { say((r.removed > 1 ? 'Breaks' : 'Break') + ' removed. Undo puts it back.'); });
}

document.addEventListener('keydown', function (e) {
  if (x3d || /^(INPUT|SELECT|TEXTAREA)$/.test((e.target && e.target.tagName) || '') || document.querySelector('dialog[open]')) return;
  if (cutTool && (e.key === 'Escape' || e.key === 'Enter')) {
    e.preventDefault(); e.stopImmediatePropagation();
    if (e.key === 'Enter') cutFinish();
    else if (cutTool.args && cutTool.args.out) { cutStop(); say(''); }
    else if (cutTool.args) { cutTool.args = cutTool.snap = null; cutTool.pts = []; cutDraw(); cutSay(); }
    else if (cutTool.pts.length) { cutTool.pts.pop(); cutDraw(); cutSay(); } else { cutStop(); say(''); }
    return;
  }
  if (!selCut) return;
  if (e.key === 'Escape') { selCut = null; draw(); e.stopImmediatePropagation(); return; }
  if (e.key !== 'Delete' && e.key !== 'Backspace') return;
  e.preventDefault(); e.stopImmediatePropagation();
  cutRemove(selCut.part === 'crop' ? 'crop' : cutShape(selCut.view, selCut.part) ? 'out' : 'break');
}, true);

// ---- toolbar and Properties ----
var cutAxisFor = null;   // the view the Shorten choice was last set for

function cutTools(f) {
  [['crop', 'Crop view. Draw around what the view shows'], ['break', 'Break view. Click where the length left out starts and ends'],
   ['out', 'Broken-out section. Draw around what is inside, then click how deep to cut in another view']].forEach(function (t) {
    var no = f && (t[0] === 'out' && !scene.model ? 'open the drawing with its model first' : cutNo(f.id, t[0])), b = $(t[0] + '-tool');
    b.disabled = !f || !!no;
    b.title = !f ? {crop: 'Crop view', 'break': 'Break view', out: 'Broken-out section'}[t[0]] + ': select a view first' : no ? no.charAt(0).toUpperCase() + no.slice(1) : t[1];
    $(t[0] + '-tools').hidden = !f || !!no;
  });
  if (!f) return;
  var cuts = cutsOf(f.id), c = cuts.crop, n = cuts.breaks.length;
  var out = cutOut(f.id), waiting = cutTool && cutTool.what === 'out' && cutTool.args;
  $('out-depth-row').hidden = !out && !waiting;
  $('out-pick').hidden = $('out-remove').hidden = !out || !!waiting;
  $('out-nothing').hidden = !out || !out.nothing || !!waiting;
  $('out-unit').textContent = cutUnit() === 1 ? 'mm' : 'in';
  if (document.activeElement !== $('out-depth')) $('out-depth').value = waiting && !waiting.out ? '' : out && out.depth ? round4(out.depth / cutUnit()) : '';
  $('crop-draw').querySelector('span').textContent = c ? 'Draw it again' : 'Draw crop';
  $('crop-edge-row').hidden = $('crop-remove').hidden = !c;
  $('crop-edge').checked = !!c && c.outline;
  $('break-draw').querySelector('span').textContent = n ? 'Add a break' : 'Draw break';
  $('break-style-row').hidden = $('break-gap-row').hidden = $('break-remove').hidden = !n;
  $('break-remove').querySelector('span').textContent = n > 1 && !(selCut && selCut.view === f.id && selCut.part !== 'crop') ? 'Remove all' : 'Remove break';
  if (n) $('break-style').value = cuts.line;
  if (n && document.activeElement !== $('break-gap')) $('break-gap').value = cuts.gap;
  if (cutAxisFor !== f.id) {                      // the longer way, until the engineer says otherwise
    cutAxisFor = f.id;
    $('break-axis').value = n ? cuts.breaks[0].axis : f.w >= f.h ? 'u' : 'v';
  }
}

// A depth in the drawing's own units.
function cutUnit() { return /^in/.test(scene.units || '') ? 25.4 : 1; }

$('out-depth').addEventListener('change', function () {
  var mm = parseFloat($('out-depth').value) * cutUnit(), out = cutOut(scene.selected_view);
  if (!(mm > 0)) return;
  if (cutTool && cutTool.what === 'out' && cutTool.args) cutDeep({depth: mm});
  else if (out) { say('Cutting the view from the model…'); run('broken_out', {id: scene.selected_view, out: out.id, depth: mm}); }
});
$('out-pick').addEventListener('click', function () {
  var id = scene.selected_view, out = cutOut(id);
  if (cutTool && cutTool.args) { cutStop(); say(''); return; }
  cutStart('out');
  cutTool.args = {id: id, out: out.id};
  $('out-draw').classList.remove('on');
  $('out-pick').classList.add('on');
  cutSay();
});
$('out-shape').addEventListener('change', function () { if (cutTool && cutTool.what === 'out' && !cutTool.args) cutStart('out'); });
['crop', 'break', 'out'].forEach(function (what) {
  ['-tool', '-draw'].forEach(function (id) {
    $(what + id).addEventListener('click', function () { if (cutTool && cutTool.what === what) { cutStop(); say(''); } else cutStart(what); });
  });
  $(what + '-remove').addEventListener('click', function () { cutRemove(what); });
});
$('crop-shape').addEventListener('change', function () { if (cutTool && cutTool.what === 'crop') cutStart('crop'); });
$('break-axis').addEventListener('change', function () { if (cutTool && cutTool.what === 'break') cutStart('break'); });
$('crop-edge').addEventListener('change', function () { run('crop_view', {id: scene.selected_view, outline: $('crop-edge').checked}); });
$('break-style').addEventListener('change', function () { run('break_view', {id: scene.selected_view, line: $('break-style').value}); });
$('break-gap').addEventListener('change', function () { run('break_view', {id: scene.selected_view, gap: parseFloat($('break-gap').value)}); });
