import assert from "node:assert/strict";
import { test } from "node:test";
import mount from "../frontend/timer.js";

function setup(t, saved) {
  let now = 1000, tick;
  t.mock.method(Date, "now", () => now);
  t.mock.method(globalThis, "setInterval", fn => {
    assert.equal(tick, undefined);
    tick = fn;
    return 42;
  });
  t.mock.method(globalThis, "clearInterval", () => { tick = undefined; });
  const previous = Object.getOwnPropertyDescriptor(globalThis, "sessionStorage");
  Object.defineProperty(globalThis, "sessionStorage", {configurable:true, value:{
    getItem: () => saved, setItem: (_, value) => { saved = value; }
  }});
  t.after(() => {
    if (previous) Object.defineProperty(globalThis, "sessionStorage", previous);
    else delete globalThis.sessionStorage;
  });
  const nodes = { output:{}, ".play":{}, ".reset":{}, select:{}, small:{} };
  const root = {querySelector: name => nodes[name], style:{setProperty(){}}};
  const open = () => mount({parentElement:{querySelector:()=>root}});
  return {open, nodes, advance: ms => { now += ms; }, running:()=>!!tick, draw:()=>tick()};
}

test("focus timer ignores broken storage and sleeps until started", t => {
  const f = setup(t, '{"minutes":-1,"left":"bad","end":999}');
  const dispose = f.open();
  assert.equal(f.nodes.output.textContent, "25:00");
  assert.equal(f.running(), false);
  f.nodes.select.value = "5";
  f.nodes.select.onchange();
  f.nodes[".play"].onclick();
  f.advance(61000);
  f.nodes[".play"].onclick();
  assert.equal(f.nodes.output.textContent, "03:59");
  assert.equal(f.running(), false);
  f.nodes[".play"].onclick();
  f.nodes[".reset"].onclick();
  assert.equal(f.nodes.output.textContent, "05:00");
  assert.equal(f.running(), false);
  dispose();
});

test("focus timer resumes after remount and stops once expired", t => {
  const f = setup(t, "bad-json");
  const dispose = f.open();
  f.nodes[".play"].onclick();
  dispose();
  assert.equal(f.running(), false);
  f.advance(10000);
  const close = f.open();
  assert.equal(f.nodes.output.textContent, "24:50");
  f.advance(1500000);
  f.draw();
  assert.equal(f.nodes.output.textContent, "00:00");
  assert.equal(f.nodes.small.textContent, "Time for a break");
  assert.equal(f.running(), false);
  close();
});
