// Keep ticks local. A single event requests a server deadline check.
export default function ({parentElement, data, setTriggerValue}) {
  const root = parentElement.querySelector(".exam-clock");
  const output = root.querySelector("output");
  const pace = root.querySelector("small");
  const end = Date.now() + data.left * 1000;
  let handle;
  const draw = () => {
    const left = Math.max(0, Math.ceil((end - Date.now()) / 1000));
    const seconds = String(left % 60).padStart(2, "0");
    output.textContent = String(Math.floor(left / 60)).padStart(2, "0") + ":" + seconds;
    pace.textContent = data.open ? Math.floor(left / data.open) + "s per unanswered question" : "Review and submit";
    root.classList.toggle("urgent", left <= Math.min(60, data.limit / 4));
    root.style.setProperty("--left", 100 * left / data.limit + "%");
    if (!left) {
      clearInterval(handle);
      pace.textContent = "Time up · Checking saved answers";
      setTriggerValue("expired", true);
    }
  };
  handle = setInterval(draw, 250);
  draw();
  return () => clearInterval(handle);
}
