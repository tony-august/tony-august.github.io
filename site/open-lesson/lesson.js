'use strict';
const byId = id => document.getElementById(id);
const canvas = document.querySelector('#pad canvas');
const context = canvas.getContext('2d');
const strokes = [];
let pointer = null;
const progressKey = 'august.openLesson.z64bb94914d3471.';
function remember(key, value) {
  try { localStorage.setItem(progressKey + key, String(value)); } catch {}
}
function remembered(key) {
  try { return localStorage.getItem(progressKey + key) === 'true'; } catch { return false; }
}
function draw() {
  const box = canvas.getBoundingClientRect();
  if (!box.width || !box.height) return;
  const scale = Math.min(window.devicePixelRatio || 1, 3);
  canvas.width = Math.round(box.width * scale);
  canvas.height = Math.round(box.height * scale);
  context.lineWidth = scale * 4;
  context.lineCap = context.lineJoin = 'round';
  context.strokeStyle = '#b42250';
  for (const stroke of strokes) {
    context.beginPath();
    for (const [i, [x, y]] of stroke.entries()) {
      if (i === 0) context.moveTo(x * canvas.width, y * canvas.height);
      else context.lineTo(x * canvas.width, y * canvas.height);
    }
    context.stroke();
  }
}
function point(e) {
  const box = canvas.getBoundingClientRect();
  return [(e.clientX - box.left) / box.width, (e.clientY - box.top) / box.height];
}
new ResizeObserver(draw).observe(byId('pad'));
canvas.onpointerdown = e => {
  if (pointer !== null || e.button !== 0) return;
  pointer = e.pointerId;
  canvas.setPointerCapture(pointer);
  strokes.push([point(e)]);
};
canvas.onpointermove = e => {
  if (pointer !== e.pointerId) return;
  strokes[strokes.length - 1].push(point(e));
  draw();
};
canvas.onpointerup = canvas.onpointercancel = canvas.onlostpointercapture = e => {
  if (pointer === e.pointerId) pointer = null;
};
byId('clear').onclick = () => { strokes.length = 0; draw(); };
byId('check').onsubmit = e => {
  e.preventDefault();
  const feedback = byId('feedback');
  if (!strokes.some(s => s.some(([x,y]) => Math.hypot(x-s[0][0],y-s[0][1]) > .025))) {
    feedback.textContent = 'Проведи линию пальцем или мышью на рабочем поле.';
    return;
  }
  const answer = new FormData(e.target);
  if (answer.get('up') !== 'palm' || answer.get('back') !== 'tips') {
    feedback.textContent = 'Сверь рабочую поверхность для каждого хода с разделом «Инструмент».';
    return;
  }
  byId('own').src = canvas.toDataURL();
  byId('attempt').hidden = true;
  byId('review').hidden = false;
  feedback.textContent = '';
  byId('review').scrollIntoView({block:'start'});
};
byId('edit').onclick = () => {
  byId('review').hidden = true;
  byId('attempt').hidden = false;
  byId('pad').scrollIntoView({block:'center'});
};
byId('done').onclick = () => {
  remember('completed', true);
  byId('feedback').textContent = 'Упражнение пройдено.';
};
if (remembered('completed')) byId('feedback').textContent = 'Упражнение пройдено.';
byId('hands').checked = remembered('hands');
byId('hands').onchange = e => remember('hands', e.target.checked);
if (new URLSearchParams(location.search).get('from') === 'telegram') byId('course-home').href = '/telegram/';
