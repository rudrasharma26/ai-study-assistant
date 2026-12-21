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
  if (!state) state = root.session || {minutes:25, left:1500, end:0};
  const persist = () => {
    root.session = state;
    try { sessionStorage.setItem(key, JSON.stringify(state)); } catch {}
  };
  duration.value = state.minutes;
  const draw = () => {
    if (state.end) {
      state.left = Math.max(0, Math.ceil((state.end - Date.now()) / 1000));
      if (!state.left) { state.end = 0; persist(); }
    }
    const two = n => String(n).padStart(2,'0');
    time.textContent = two(Math.floor(state.left / 60)) + ':' + two(state.left % 60);
    toggle.textContent = state.end ? 'Pause' : state.left === 0 ? 'Again' : state.left === state.minutes*60 ? 'Start' : 'Resume';
    duration.disabled = !!state.end;
    caption.textContent = state.end ? 'Focusing' : state.left ? 'Focus timer' : 'Time for a break';
    root.style.setProperty('--sweep', 360 * (1-state.left/(state.minutes*60)) + 'deg');
  };
  duration.onchange = reset.onclick = () => {
    state.minutes = Number(duration.value);
    state.end = 0;
    state.left = state.minutes * 60;
    persist(); draw();
  };
  toggle.onclick = () => {
    if (!state.left) state.left = state.minutes * 60;
    state.end = state.end ? 0 : Date.now() + state.left * 1000;
    persist(); draw();
  };
  draw();
  const id = setInterval(draw, 500);
  return () => clearInterval(id);
}
