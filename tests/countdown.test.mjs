import assert from "node:assert/strict";
import { test } from "node:test";
import mount from "../frontend/countdown.js";

test("countdown catches up after suspension and requests one deadline check", t => {
  let now = 1000, tick, cleared = false;
  t.mock.method(Date, "now", () => now);
  t.mock.method(globalThis, "setInterval", fn => { tick = fn; return 42; });
  t.mock.method(globalThis, "clearInterval", id => { cleared = id === 42; });
  const output = {}, pace = {}, events = [];
  const root = {
    querySelector: tag => tag === "output" ? output : pace,
    style: {setProperty() {}}, classList: {toggle() {}}
  };
  const dispose = mount({
    parentElement: { querySelector: () => root }, data: {limit:120, left:95, open:2},
    setTriggerValue: (...args) => events.push(args)
  });
  assert.equal(output.textContent, "01:35");
  now += 90000;
  tick();
  assert.equal(output.textContent, "00:05");
  assert.equal(events.length, 0);
  now += 7000;
  tick();
  assert.equal(output.textContent, "00:00");
  assert.deepEqual(events, [["expired",true]]);
  assert.ok(cleared);
  dispose();
});
