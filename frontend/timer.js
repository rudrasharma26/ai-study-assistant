// Stateful in this tab only. Never request a Streamlit rerun for clock ticks.
export default function ({ parentElement }) {
  const root = parentElement.querySelector('.clock');
  const time = root.querySelector('output');
  const toggle = root.querySelector('.play');
  const reset = root.querySelector('.reset');
  const duration = root.querySelector('select');
  const caption = root.querySelector('small');
  const key = 'studyverse.focus.v1';
  let state;
  try { state = JSON.parse(sessionStorage.getItem(key)); } catch {}
  const valid = value => value && [5,15,25,45].includes(value.minutes)
    && Number.isInteger(value.left) && value.left >= 0 && value.left <= value.minutes*60
    && Number.isSafeInteger(value.end) && value.end >= 0;
  if (!valid(state)) state = valid(root.session) ? root.session : {minutes:25, left:1500, end:0};
  let id;
  const stop = () => {
    if (id !== undefined) clearInterval(id);
    id = undefined;
  };
  const persist = () => {
    root.session = state;
    try { sessionStorage.setItem(key, JSON.stringify(state)); } catch {}
  };
  duration.value = state.minutes;
  const draw = () => {
    if (state.end) {
      state.left = Math.max(0, Math.min(state.minutes*60, Math.ceil((state.end - Date.now()) / 1000)));
      if (!state.left) { state.end = 0; persist(); }
    }
    const two = n => String(n).padStart(2,'0');
    time.textContent = two(Math.floor(state.left / 60)) + ':' + two(state.left % 60);
    toggle.textContent = state.end ? 'Pause' : state.left === 0 ? 'Again' : state.left === state.minutes*60 ? 'Start' : 'Resume';
    duration.disabled = !!state.end;
    const message = state.end ? 'Focusing' : state.left ? 'Focus timer' : 'Time for a break';
    if (caption.textContent !== message) caption.textContent = message;
    if (!state.end) stop();
    else if (id === undefined) id = setInterval(draw, 1000);
    root.style.setProperty('--sweep', 360 * (1-state.left/(state.minutes*60)) + 'deg');
  };
  duration.onchange = reset.onclick = () => {
    state.minutes = Number(duration.value);
    state.end = 0;
    state.left = state.minutes * 60;
    persist(); draw();
  };
  toggle.onclick = () => {
    // A sleeping tab may not have drawn its most recent tick before a pause.
    if (state.end) {
      draw();
      if (!state.end) return;
    }
    if (!state.left) state.left = state.minutes * 60;
    state.end = state.end ? 0 : Date.now() + state.left * 1000;
    persist(); draw();
  };
  draw();
  return stop;
}
