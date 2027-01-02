// The official tolerance blocks and sheet templates (ADR-393): controlled files in the vault. Everyone signed in can look; an app owner starts
// a change, edits with a live sample, saves, and submits; an approver sees what changed and approves it or sends it back. The open drawing is
// never touched: a new drawing, or a Rebuild, takes the approved rev. sparkCAD decides who may do what; this page shows what it answers.
'use strict';

var std = null;        // {rows, owner, choices, now: the opened one, content: as typed, sel: box id, dirty, ask: number of the last look asked for}

function stdSay(text, bad) {
  $('std-msg').textContent = text || '';
  $('std-msg').className = bad ? 'bad' : '';
}

function stdPost(command, args) { return post(command, args).then(function (r) { return r.result; }); }

function stdFail(err) {
  if (err.scene) { $('std-dialog').close(); load(err.scene); showError(err); return; }
  var t = err.message || String(err);
  stdSay(t.charAt(0).toUpperCase() + t.slice(1), true);
  $('std-dialog').removeAttribute('aria-busy');
}

$('std-open').addEventListener('click', function () {
  std = null;
  $('std-list').innerHTML = '';
  $('std-form').innerHTML = '';
  stdBlank();
  $('std-dialog').showModal();
  stdSay('Asking sparkCAD…');
  stdPost('standards_list', {}).then(function (r) {
    std = {rows: r.rows, owner: r.owner, choices: r.choices, now: null, ask: 0};
    stdSay(r.owner ? 'Pick a block or template. You are an app owner, so you can change them.' : 'Pick one to look at. An app owner can change them.');
    stdList();
  }).catch(stdFail);
});

function stdBlank() {
  $('std-name').textContent = $('std-state').textContent = '';
  $('std-pics').innerHTML = $('std-problems').innerHTML = $('std-actions').innerHTML = '';
  $('std-changes').hidden = $('std-history').hidden = $('std-whole-row').hidden = true;
}

function stdLeave(then) {
  if (!std || !std.dirty) { then(); return; }
  stdAsk('Leave without saving?', '', 'Leave', then);
}

$('std-close').addEventListener('click', function () { stdLeave(function () { $('std-dialog').close(); }); });
$('std-dialog').addEventListener('cancel', function (e) {
  if (e.target !== this) return;
  e.preventDefault();
  stdLeave(function () { $('std-dialog').close(); });
});

// One question: label '' asks for a yes only.
function stdAsk(title, label, ok, then, value) {
  var d = $('std-ask');
  $('std-ask-title').textContent = title;
  $('std-ask-label').textContent = label;
  $('std-ask-label').parentNode.hidden = !label;
  $('std-ask-text').value = value || '';
  $('std-ask-text').required = !!label;
  $('std-ask-ok').textContent = ok;
  d.returnValue = 'cancel';
  d.onclose = function () { if (d.returnValue === 'ok') then($('std-ask-text').value.trim()); };
  d.showModal();
}

function stdList() {
  var group = null, html = std.owner ? '<button type="button" id="std-new">New tolerance block…</button>' : '';
  std.rows.filter(function (r) { return r.kind === 'block'; }).concat(std.rows.filter(function (r) { return r.kind !== 'block'; })).forEach(function (r) {
    if (r.group !== group) {
      html += '<h3>' + esc(r.group) + '</h3>';
    }
    group = r.group;
    var on = std.now && std.now.kind === r.kind && std.now.key === r.key;
    var mark = r.state === 'submitted' ? 'submitted' : r.state ? 'changing' : r.retired ? 'retired' : r.rev ? 'Rev ' + r.rev : 'built in';
    html += '<button type="button" data-kind="' + r.kind + '" data-key="' + esc(r.key) + '"' + (on ? ' class="on" aria-current="true"' : '') + '><span>' + esc(r.name) +
      '</span><small' + (r.state ? ' class="open"' : '') + '>' + esc(mark) + '</small></button>';
  });
  $('std-list').innerHTML = html;
}

$('std-list').addEventListener('click', function (e) {
  var b = e.target.closest('button');
  if (!b) return;
  if (b.id === 'std-new') {
    stdLeave(function () {
      var from = std.now && std.now.kind === 'block' ? std.now.key : 'general';
      stdAsk('New tolerance block', 'What is it for? It starts with the numbers of ' + stdRow('block', from).name + '.', 'Start', function (name) {
        stdStep('new', {name: name}, 'block', from);
      });
    });
    return;
  }
  stdLeave(function () {
    stdSay('');
    stdPost('standards_open', {kind: b.dataset.kind, key: b.dataset.key}).then(stdShow).catch(stdFail);
  });
});

function stdRow(kind, key) { return std.rows.filter(function (r) { return r.kind === kind && r.key === key; })[0] || {name: key}; }

function stdMay() { var n = std.now; return n.state === 'editing' && n.mine; }

function stdShow(now) {
  std.now = now;
  std.content = now.typed;
  std.dirty = false;
  std.sel = null;
  std.was = JSON.stringify(now.typed);
  $('std-history').hidden = true;
  $('std-whole-row').hidden = now.kind === 'block';
  stdList();
  stdForm();
  stdLook(now.looks);
  stdButtons();
}

function stdButtons() {
  var n = std.now, rows = [], name = (std.content || {}).name || stdRow(n.kind, n.key).name;
  $('std-name').textContent = name;
  $('std-state').textContent = n.state === 'submitted' ? 'Rev ' + n.next + ', waits for approval, by ' + n.by : n.state ? 'Rev ' + n.next + ', being changed by ' + (n.mine ? 'you' : n.by) :
    n.retired ? 'Retired' : n.rev ? 'Rev ' + n.rev + ', approved' : 'Built in, not in the vault yet';
  function add(step, text, title, primary) { rows.push('<button type="button" data-step="' + step + '"' + (primary ? ' class="primary"' : '') + ' title="' + esc(title) + '">' + esc(text) + '</button>'); }
  if (n.rev) add('history', 'History', 'Every approved rev, and who approved it');
  if (!n.state && n.owner) {
    if (n.retired) add('unretire', 'Bring back…', 'Starts a change that puts it in the list again');
    else {
      if (n.kind === 'block' && n.rev && n.key !== 'general') add('retire', 'Retire…', 'Starts a change that takes it out of the list. Drawings that have it keep it');
      add('start', 'Change', 'Checks it out to you. The approved one stays in use until the change is approved', true);
    }
  }
  if (stdMay()) {
    add('drop', 'Discard change…', 'The approved one stays as it is');
    add('save', 'Save', 'Keep what you typed; nobody else sees it in use yet');
    add('submit', 'Submit for approval…', 'The approver sees what changed', true);
  }
  if (n.state === 'submitted') {
    if (n.mine) add('drop', 'Discard change…', 'The approved one stays as it is');
    if (n.may_approve) { add('send_back', 'Send back…', 'The change goes back to be put right'); add('approve', 'Approve Rev ' + n.next, 'New drawings, and a Rebuild, take it from now on', true); }
  }
  $('std-actions').innerHTML = rows.join('');
  if (n.sent_back && n.state === 'editing') stdSay('Sent back: ' + n.sent_back);
  else if (n.state === 'submitted' && n.note) stdSay(n.by + ': ' + n.note);
}

$('std-actions').addEventListener('click', function (e) {
  var step = (e.target.closest('button') || {dataset: {}}).dataset.step;
  if (!step) return;
  if (step === 'history') { stdHistory(); return; }
  if (step === 'submit') { stdAsk('Submit for approval', 'What changed, and why?', 'Submit', function (t) { stdStep('submit', {content: std.content, note: t}); }, std.now.note); return; }
  if (step === 'send_back') { stdAsk('Send back', 'What has to change?', 'Send back', function (t) { stdStep('send_back', {reason: t, version: std.now.version}); }); return; }
  if (step === 'drop') { stdAsk('Discard this change?', '', 'Discard', function () { stdStep('drop', {}); }); return; }
  if (step === 'retire' || step === 'unretire') {
    var c = JSON.parse(JSON.stringify(std.content));
    c.retired = step === 'retire';
    stdStep('start', {content: c});
    return;
  }
  stdStep(step, step === 'save' ? {content: std.content} : step === 'approve' ? {version: std.now.version} : {});
});

var STD_SAID = {start: 'Checked out to you. The approved one stays in use.', 'new': 'A new block, checked out to you. Say what it is for, and its numbers.', save: 'Saved.',
                submit: 'Submitted for approval.', approve: 'Approved. New drawings take it; an older drawing takes it at its next Rebuild.', send_back: 'Sent back.', drop: 'The change is discarded.'};

function stdStep(step, args, kind, key) {
  var d = $('std-dialog');
  if (d.getAttribute('aria-busy')) return;
  d.setAttribute('aria-busy', 'true');
  args.step = step;
  args.kind = kind || std.now.kind;
  args.key = key || std.now.key;
  stdPost('standards_step', args).then(function (r) {
    d.removeAttribute('aria-busy');
    std.rows = r.rows;
    stdSay('');
    if (r.open) stdShow(r.open); else { std.now = null; std.dirty = false; $('std-form').innerHTML = ''; stdBlank(); stdList(); }
    stdSay(STD_SAID[step]);
    if (step === 'approve') run('set_sheet', {sheet: scene.sheet.id});       // the open drawing's lists show it
  }).catch(stdFail);
}

// ---- the sample, what is wrong, what changed ----
function stdTyped() {
  std.dirty = JSON.stringify(std.content) !== std.was;
  var ask = ++std.ask;
  clearTimeout(std.timer);
  std.timer = setTimeout(function () {
    stdPost('standards_look', {kind: std.now.kind, key: std.now.key, content: std.content}).then(function (r) { if (std && ask === std.ask) stdLook(r); }).catch(stdFail);
  }, 150);
}

function stdLook(r) {
  if (r.error) {
    $('std-problems').innerHTML = '<li class="stop">' + esc(r.error) + '</li>';
    return;
  }
  $('std-pics').classList.toggle('edit', stdMay());
  $('std-pics').innerHTML = r.pictures.map(function (p) { return '<figure>' + p[1] + (p[0] ? '<figcaption>' + esc(p[0]) + '</figcaption>' : '') + '</figure>'; }).join('');
  $('std-problems').innerHTML = (std.now.state ? r.problems : []).map(function (p) { return '<li' + (p[1] ? ' class="stop"' : '') + '>' + esc(p[0]) + '</li>'; }).join('');
  $('std-changes').hidden = !std.now.state || !r.changes.length;
  $('std-changes').querySelector('tbody').innerHTML = r.changes.map(function (c) { return '<tr><td>' + esc(c[0]) + '</td><td>' + esc(c[1]) + '</td><td>' + esc(c[2]) + '</td></tr>'; }).join('');
  if (std.now.kind === 'template') stdBoxes();
}

function stdHistory() {
  var box = $('std-history');
  if (!box.hidden) { box.hidden = true; return; }
  stdPost('standards_history', {kind: std.now.kind, key: std.now.key}).then(function (r) {
    std.history = r.rows;
    box.hidden = false;
    box.querySelector('tbody').innerHTML = r.rows.map(function (h, i) {
      return '<tr><td>Rev ' + esc(h.rev) + '</td><td>' + esc(h.note) + '</td><td>' + esc(h.by) + '</td><td>' + esc(h.approved_by ? 'approved by ' + h.approved_by + ', ' + String(h.approved_at).slice(0, 10) : '') +
        '</td><td>' + (i && std.now.owner && !std.now.state ? '<button type="button" data-rev="' + i + '" title="Starts a change with what this rev said. It still needs approval">Roll back to this…</button>' : '') + '</td></tr>';
    }).join('');
    box.scrollIntoView({block: 'nearest'});
  }).catch(stdFail);
}

$('std-history').addEventListener('click', function (e) {
  var b = e.target.closest('button[data-rev]');
  if (b) stdStep('start', {content: std.history[+b.dataset.rev].content});
});

// ---- the form ----
function stdForm() {
  var f = $('std-form');
  f.innerHTML = '<fieldset' + (stdMay() ? '' : ' disabled') + '>' + (std.now.kind === 'block' ? stdBlockForm() : stdTemplateForm()) + '</fieldset>';
}

function stdField(label, name, value, more) {
  return '<label class="row"><span>' + esc(label) + '</span><input type="text" data-f="' + name + '" value="' + esc(value === null || value === undefined ? '' : String(value)) + '" ' + (more || '') + '></label>';
}

function stdPick(label, name, value, options) {
  return '<label class="row"><span>' + esc(label) + '</span><select data-f="' + name + '">' + options.map(function (o) {
    return '<option value="' + esc(o[0]) + '"' + (o[0] === value ? ' selected' : '') + '>' + esc(o[1]) + '</option>';
  }).join('') + '</select></label>';
}

function stdNum(path, value, label) {
  return '<input type="text" inputmode="decimal" data-n="' + path + '" value="' + (value === null || value === undefined ? '' : value) + '" aria-label="' + esc(label) + '">';
}

function stdBlockForm() {
  var c = std.content, rows = std.choices.rows, html = stdField('Name', 'name', c.name, 'maxlength="80"') + stdField('Group', 'group', c.group, 'maxlength="40"');
  function values(title, part) {
    html += '<h3>' + title + '</h3><div class="grid"><b></b><b>Inches</b><b>Millimeters</b>';
    [0, 1, 2].forEach(function (i) {
      html += '<b>' + rows['in'][i] + ' / ' + rows.mm[i] + '</b>' + stdNum('in' + part + '.' + i, (c['in' + part] || [])[i], title + ' ' + rows['in'][i] + ' inches') +
        stdNum('mm' + part + '.' + i, (c['mm' + part] || [])[i], title + ' ' + rows.mm[i] + ' millimeters');
    });
    html += '</div>';
  }
  if (c.harness) {
    html += '<h3>Wire length, plus only</h3><div class="grid"><b>Up to</b><b>Length</b><b>Plus</b>';
    ['in', 'mm'].forEach(function (u) {
      c.harness[u].forEach(function (r, i) {
        var last = i === c.harness[u].length - 1;
        html += '<b>' + (last ? 'longer' : u) + '</b>' + (last ? '<b>in percent</b>' : stdNum('harness.' + u + '.' + i + '.0', r[0], 'Length ' + u)) + stdNum('harness.' + u + '.' + i + '.1', r[1], 'Plus ' + u);
      });
    });
    html += '</div>';
  } else if (!c.adds) {
    values(c.in_height ? 'Width and length, ±' : 'Values, ±', '');
    html += '<label><input type="checkbox" data-c="height"' + (c.in_height ? ' checked' : '') + '> Other values for the height (3D prints)</label>';
    if (c.in_height) values('Height, ±', '_height');
    html += '<div class="grid"><b>Large sizes, ± %</b>' + stdNum('percent', c.percent, 'Percent of a large size') + '<b>empty: none</b></div>';
  }
  if (!c.adds) html += '<h3>Angles, ± degrees</h3><div class="grid"><b></b>' + stdNum('angle', c.angle, 'Angles') + '<b></b><b>Long bend</b>' + stdNum('angle_long', c.angle_long, 'Angles of a long bend') + '<b>empty: the same</b></div>';
  html += '<h3>When a drawing takes it by itself</h3><div class="ticks">' + std.choices.processes.map(function (p) {
    return '<label><input type="checkbox" data-p="' + p[0] + '"' + (c.process.indexOf(p[0]) >= 0 ? ' checked' : '') + '> ' + esc(p[1]) + '</label>';
  }).join('') + '</div>' + stdField('Other words', 'words', c.words.join(', '), 'placeholder="WIRE EDM, EDM" title="Words in a process note that mean this block. Commas between them"') +
    stdPick('Material', 'material', c.material, std.choices.materials) +
    stdPick('Thickness', 'thick', !c.thick ? '' : c.thick.over ? 'over' : 'under', [['', 'Any'], ['under', 'Thinner than'], ['over', 'Thicker than']]) +
    (c.thick ? '<div class="grid"><b>Limit, in</b>' + stdNum('thick.in', c.thick['in'], 'Thickness limit in inches') + '<label><input type="checkbox" data-c="limit"' + (c.thick.limit ? ' checked' : '') + '> that size too</label></div>' : '');
  html += '<h3>Lines of its own</h3><textarea rows="2" data-l="in" placeholder="In inches, one a line" aria-label="Lines in inches">' + esc(((c.lines || {})['in'] || []).join('\n')) +
    '</textarea><textarea rows="2" data-l="mm" placeholder="In millimeters, one a line" aria-label="Lines in millimeters">' + esc(((c.lines || {}).mm || []).join('\n')) + '</textarea>';
  return html;
}

// What a changed field does to the record. True when the form has other boxes now.
function stdTake(el) {
  var c = std.content, d = el.dataset;
  if (d.n) {
    var at = c, path = d.n.split('.'), last = path.pop();
    path.forEach(function (k) { if (!at[k]) at[k] = []; at = at[k]; });
    at[last] = el.value.trim() === '' ? null : isFinite(el.value) ? Number(el.value) : el.value;
  } else if (d.p) {
    c.process = c.process.filter(function (k) { return k !== d.p; }).concat(el.checked ? [d.p] : []);
  } else if (d.l) {
    c.lines = c.lines || {'in': [], mm: []};
    c.lines[d.l] = el.value.split('\n').filter(function (t) { return t.trim(); });
    if (!c.lines['in'].length && !c.lines.mm.length) c.lines = null;
  } else if (d.c === 'height') {
    c.in_height = el.checked ? (c['in'] || []).slice() : null;
    c.mm_height = el.checked ? (c.mm || []).slice() : null;
    return true;
  } else if (d.c === 'limit') c.thick.limit = el.checked;
  else if (d.f === 'thick') {
    c.thick = el.value ? {'in': (c.thick || {})['in'] || 0.25, over: el.value === 'over', limit: el.value === 'over'} : null;
    return true;
  } else if (d.f === 'words') c.words = el.value.split(',').map(function (t) { return t.trim(); }).filter(Boolean);
  else if (d.f && std.now.kind === 'block') c[d.f] = el.value;
  else return stdTakeBox(el);
  return false;
}

$('std-form').addEventListener('submit', function (e) { e.preventDefault(); });
$('std-form').addEventListener('input', function (e) {
  if (!stdMay()) return;
  if (stdTake(e.target)) stdForm();
  if (e.target.dataset.f === 'name') $('std-name').textContent = e.target.value;
  stdTyped();
});

// ---- a sheet template: its boxes on the picture ----
function stdBox() { return std.content.boxes.filter(function (b) { return b.id === std.sel; })[0]; }

function stdTemplateForm() {
  var b = stdBox(), fields = std.choices.fields, html = '';
  if (stdMay()) html += '<p class="muted">Click a box. Drag it to move it, drag its corner to size it, or type below. Edges snap to other boxes; Alt lets go.</p>';
  if (b) {
    html += '<h3>Box</h3>' + stdPick('Shows', 'field', b.field, fields) + stdField('Label', 'label', b.label, 'maxlength="40"') + (b.field === 'static' ? stdField('Text', 'text', b.text, 'maxlength="120"') : '') +
      '<div class="grid"><b>From left, up</b>' + stdNum('x', b.x, 'From the left, mm') + stdNum('y', b.y, 'From the bottom, mm') + '<b>Width, height</b>' + stdNum('w', b.w, 'Width, mm') + stdNum('h', b.h, 'Height, mm') + '</div>' +
      '<div class="actions"><button type="button" data-b="remove">Remove box</button></div>';
  } else html += '<p class="muted">No box is picked.</p>';
  html += '<h3>New box</h3>' + '<label class="row"><span>Shows</span><select id="std-add">' + fields.map(function (f) { return '<option value="' + f[0] + '"' + (f[0] === 'static' ? ' selected' : '') + '>' + esc(f[1]) + '</option>'; }).join('') +
    '</select></label><div class="actions"><button type="button" data-b="add">Add box</button></div><p class="muted">The Spark logo is locked. Your box only says where it goes and how large it is.</p>';
  return html;
}

function stdTakeBox(el) {
  var b = stdBox(), d = el.dataset;
  if (!b) return false;
  if (d.n) b[d.n] = el.value.trim() !== '' && isFinite(el.value) ? Number(el.value) : el.value;
  else if (d.f) b[d.f] = el.value;
  return d.f === 'field';
}

$('std-form').addEventListener('click', function (e) {
  var what = (e.target.closest('button') || {dataset: {}}).dataset.b, c = std && std.content;
  if (!what || !stdMay()) return;
  if (what === 'remove') {
    c.boxes = c.boxes.filter(function (b) { return b.id !== std.sel; });
    std.sel = null;
  } else {
    var n = 1, field = $('std-add').value, top = Math.max.apply(null, c.boxes.map(function (b) { return b.y + b.h; }));
    while (c.boxes.some(function (b) { return b.id === 'box' + n; })) n++;
    std.sel = 'box' + n;
    c.boxes.push({id: std.sel, field: field, label: field === 'static' ? 'NOTE' : stdFieldName(field).toUpperCase(), text: field === 'static' ? 'TEXT' : '', x: c.width - 50, y: top, w: 40, h: 10});
  }
  stdForm();
  stdTyped();
});

function stdFieldName(field) { return (std.choices.fields.filter(function (f) { return f[0] === field; })[0] || ['', field])[1]; }

// The boxes to click lie over the drawn sheet. While one is dragged only its outline moves; the sheet is drawn again when it is let go.
function stdBoxes() {
  var svg = $('std-pics').querySelector('svg'), c = std.content, H = c.height;
  if (!svg) return;
  if (!$('std-whole').checked) {
    var x0 = Math.min.apply(null, c.boxes.map(function (b) { return +b.x; })) - 14, y1 = Math.max.apply(null, c.boxes.map(function (b) { return +b.y + +b.h; })) + 14;
    if (isFinite(x0) && isFinite(y1)) svg.setAttribute('viewBox', [x0, H - y1, c.width - x0, y1].join(' '));
  }
  c.boxes.forEach(function (b) {
    var r = document.createElementNS(NS, 'rect');
    r.setAttribute('class', 'tbox' + (b.id === std.sel ? ' sel' : ''));
    r.dataset.id = b.id;
    stdPut(r, b, H);
    svg.appendChild(r);
  });
  var b = stdBox();
  if (b && stdMay()) {
    var g = document.createElementNS(NS, 'rect');
    g.setAttribute('class', 'tgrip');
    stdGrip(g, b, H);
    svg.appendChild(g);
  }
}

function stdPut(r, b, H) { r.setAttribute('x', b.x); r.setAttribute('y', H - b.y - b.h); r.setAttribute('width', Math.max(0.1, b.w)); r.setAttribute('height', Math.max(0.1, b.h)); }
function stdGrip(g, b, H) { g.setAttribute('x', +b.x + +b.w - 1.5); g.setAttribute('y', H - b.y - 1.5); g.setAttribute('width', 3); g.setAttribute('height', 3); }

$('std-whole').addEventListener('change', stdTyped);

var stdDrag = null;

function stdAt(svg, e) {
  var p = new DOMPoint(e.clientX, e.clientY).matrixTransform(svg.getScreenCTM().inverse());
  return [p.x, std.content.height - p.y];
}

// The nearest line of another box or of the border within 1.5 mm of one of these edges; else whole half millimeters.
function stdSnap(edges, axis, skip, free) {
  if (free) return 0;
  var c = std.content, size = axis ? 'h' : 'w', from = axis ? 'y' : 'x', best = null, lines = [10, (axis ? c.height : c.width) - 10];
  c.boxes.forEach(function (b) { if (b.id !== skip) lines.push(+b[from], +b[from] + +b[size]); });
  edges.forEach(function (v) { lines.forEach(function (l) { if (Math.abs(l - v) <= 1.5 && (best === null || Math.abs(l - v) < Math.abs(best))) best = l - v; }); });
  return best === null ? Math.round(edges[0] * 2) / 2 - edges[0] : best;
}

$('std-pics').addEventListener('pointerdown', function (e) {
  if (!std || !std.now || std.now.kind !== 'template') return;
  var svg = e.target.closest('svg'), grip = e.target.classList.contains('tgrip'), id = grip ? std.sel : e.target.dataset.id;
  if (!svg) return;
  if (!id) { if (std.sel) { std.sel = null; stdForm(); stdMarks(svg); } return; }
  if (id !== std.sel) { std.sel = id; stdForm(); stdMarks(svg); }
  if (!stdMay()) return;
  var b = stdBox();
  stdDrag = {svg: svg, grip: grip, at: stdAt(svg, e), was: {x: +b.x, y: +b.y, w: +b.w, h: +b.h}, moved: false};
  $('std-pics').setPointerCapture(e.pointerId);
});

function stdMarks(svg) {
  svg.querySelectorAll('.tbox, .tgrip').forEach(function (r) { r.remove(); });
  stdBoxes();
}

$('std-pics').addEventListener('pointermove', function (e) {
  if (!stdDrag) return;
  var d = stdDrag, p = stdAt(d.svg, e), dx = p[0] - d.at[0], dy = p[1] - d.at[1], b = stdBox(), w = d.was, two = function (v) { return Math.round(v * 1000) / 1000; };
  if (!d.moved && Math.hypot(dx, dy) < 0.5) return;
  d.moved = true;
  if (d.grip) {
    var right = w.x + w.w + dx, low = w.y + dy;
    right += stdSnap([right], 0, b.id, e.altKey);
    low += stdSnap([low], 1, b.id, e.altKey);
    b.w = two(Math.max(3, right - w.x));
    b.y = two(Math.min(w.y + w.h - 3, low));
    b.h = two(w.y + w.h - b.y);
  } else {
    b.x = two(w.x + dx + stdSnap([w.x + dx, w.x + dx + w.w], 0, b.id, e.altKey));
    b.y = two(w.y + dy + stdSnap([w.y + dy, w.y + dy + w.h], 1, b.id, e.altKey));
  }
  stdPut(d.svg.querySelector('.tbox.sel'), b, std.content.height);
  stdGrip(d.svg.querySelector('.tgrip'), b, std.content.height);
});

$('std-pics').addEventListener('pointerup', function () {
  var d = stdDrag;
  stdDrag = null;
  if (d && d.moved) { stdForm(); stdTyped(); }
});
