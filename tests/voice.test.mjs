// Simulated speech events, without opening a microphone or contacting a provider.
import assert from "node:assert/strict";
import {test} from "node:test";
import mount from "../frontend/voice.js";

function setup(supported = true) {
  let events = [], recognizer;
  class Speech {
    start() { recognizer = this; }
    abort() { this.aborted = true; }
  }
  const fields = Object.fromEntries(["select",".record","p","textarea",".apply"].map(key =>
    [key, {value:"",classList:{add(){},remove(){}}}]));
  fields.select.value = "hi-IN";
  globalThis.window = supported ? {webkitSpeechRecognition:Speech} : {};
  globalThis.IntersectionObserver = class {observe(){} disconnect(){}};
  globalThis.document = {addEventListener(){},removeEventListener(){}};
  const dispose = mount({
    parentElement:{querySelector:key=>fields[key]},
    setTriggerValue:(name,text)=>events.push([name,text])
  });
  return {fields,events,dispose,start:()=>{fields[".record"].onclick();return recognizer;}};
}

test("preview, edit and explicitly confirm a transcript", () => {
  const {fields,start,events,dispose} = setup();
  const speech = start();
  assert.equal(speech.lang,"hi-IN");
  const result = [{transcript:" प्रकाश "}];
  speech.onresult({resultIndex:0,results:[result]});
  assert.equal(fields.textarea.value,"");
  result.isFinal = true;
  speech.onresult({resultIndex:0,results:[result]});
  assert.equal(fields.textarea.value,"प्रकाश");
  assert.deepEqual(events,[]);
  fields.textarea.value = "प्रकाश संश्लेषण";
  fields[".apply"].onclick();
  assert.deepEqual(events,[["transcript","प्रकाश संश्लेषण"]]);
  assert.ok(speech.aborted);
  dispose();
});

test("recover after denied permission, network errors and interrupted dictation", () => {
  const {fields,start,events,dispose} = setup();
  start().onerror({error:"not-allowed"});
  assert.match(fields.p.textContent,/blocked/);
  start().onerror({error:"network"});
  assert.match(fields.p.textContent,/offline/);
  const active = start();
  dispose();
  assert.ok(active.aborted);
  assert.deepEqual(events,[]);
});

test("show keyboard fallback on unsupported browsers", () => {
  const {fields,events} = setup(false);
  assert.ok(fields[".record"].disabled);
  assert.match(fields.p.textContent,/keyboard/);
  assert.deepEqual(events,[]);
});
