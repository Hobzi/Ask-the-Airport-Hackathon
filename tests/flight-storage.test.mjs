import assert from "node:assert/strict";
import {readFileSync} from "node:fs";
import test from "node:test";
import vm from "node:vm";

const html = readFileSync(new URL("../static/index.html", import.meta.url), "utf8");
const [, script] = html.match(/<script>([\s\S]*?)<\/script>/);
const key = "ata.flight";

function openChat(localStorage) {
  const element = {dataset: {}, addEventListener() {}, setAttribute() {}, querySelectorAll: () => []};
  const page = vm.createContext({
    localStorage, URLSearchParams, location: {search: ""}, navigator: {language: "en"},
    document: {getElementById: () => element},
    fetch: async () => ({ok: false}), setInterval() {},
  });
  vm.runInContext(script, page);
  return page;
}

test("myFlight removes corrupt or expired data and forgets the previous flight", () => {
  const values = new Map();
  const page = openChat({
    getItem: key => values.get(key) ?? null,
    setItem: (key, value) => values.set(key, value),
    removeItem: key => values.delete(key),
  });
  const record = (no, t = Date.now()) => JSON.stringify({no, t});
  for (const raw of [
    "{", "null", "17", "[]", "{}", record(1234), record(["KL1234"]), record("kl1234"),
    record("A!1"), record("AB"), record("ABCDEFGHI"), record("KL1234", 0),
  ]) {
    page.setFlight("KL1234");
    assert.equal(page.myFlight(), "KL1234");
    values.set(key, raw);
    assert.equal(page.myFlight(), null, raw);
    assert.equal(values.has(key), false, raw);
    assert.equal(page.myFlight(), null);
  }
  for (const no of ["AB1", "AB12345C"]) {
    values.set(key, record(no));
    assert.equal(page.myFlight(), no);
    assert.ok(values.has(key));
  }
});

test("myFlight still uses tab memory when storage is unavailable", () => {
  function blocked() { throw new Error("Storage is unavailable"); }
  const page = openChat({getItem: blocked, setItem: blocked, removeItem: blocked});
  page.setFlight("HV6491");
  assert.equal(page.myFlight(), "HV6491");
  page.setFlight(null);
  assert.equal(page.myFlight(), null);
});
