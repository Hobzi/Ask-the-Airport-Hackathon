import assert from "node:assert/strict";
import {readFileSync} from "node:fs";
import test from "node:test";
import vm from "node:vm";

const html = readFileSync(new URL("../static/index.html", import.meta.url), "utf8");
const [, script] = html.match(/<script>([\s\S]*?)<\/script>/);
const key = "ata.flight";

function openChat(localStorage, {search = "", addresses = []} = {}) {
  const element = {dataset: {}, addEventListener() {}, setAttribute() {}, querySelectorAll: () => []};
  const page = vm.createContext({
    localStorage, URLSearchParams, location: {search, pathname: "/", hash: ""}, navigator: {language: "en"},
    history: {replaceState: (state, title, address) => addresses.push(address)},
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

const chatKey = "ata.chat";
const day = 24 * 60 * 60 * 1000;

function memoryStorage() {
  const values = new Map();
  const storage = {
    getItem: key => values.get(key) ?? null,
    setItem: (key, value) => values.set(key, value),
    removeItem: key => values.delete(key),
  };
  return {values, storage};
}

function answer(headline) {
  return {
    headline,
    facts: [{text: "Open 24/7.", source_id: "svc-pharmacy", kind: "info"}],
    sources: [{id: "svc-pharmacy", title: "Schiphol pharmacy", url: "https://www.schiphol.nl/", fetched_at: null}],
    data_mode: "live",
  };
}

test("chat history keeps the last 20 answers on the device", () => {
  const {values, storage} = memoryStorage();
  const page = openChat(storage);
  for (let i = 1; i <= 25; i++) page.saveExchange(`Question ${i}`, answer(`Answer ${i}`));
  const saved = Array.from(page.loadChat(), item => item.q);
  assert.equal(saved.length, 20);
  assert.equal(saved[0], "Question 6");
  assert.equal(saved.at(-1), "Question 25");
  assert.ok(values.has(chatKey));
});

test("chat history is forgotten when corrupt, unsafe or a day old", () => {
  const {values, storage} = memoryStorage();
  const page = openChat(storage);
  const item = (a = answer("Pharmacy"), t = Date.now()) => ({q: "Is there a pharmacy?", a, t});
  const unsafe = answer("Pharmacy");
  unsafe.sources[0].url = "javascript:alert(1)";
  for (const raw of [
    "{", "null", "17", "{}", "[]", JSON.stringify([{}]),
    JSON.stringify([item({headline: "No facts"})]),
    JSON.stringify([item(unsafe)]),
    JSON.stringify([item(undefined, Date.now() - day - 1)]),
    JSON.stringify(Array.from({length: 21}, () => item())),
  ]) {
    values.set(chatKey, raw);
    assert.equal(page.loadChat().length, 0, raw);
    assert.equal(values.has(chatKey), false, raw);
  }
  values.set(chatKey, JSON.stringify([item(undefined, Date.now() - day + 60000)]));
  assert.equal(page.loadChat().length, 1);
});

test("chat history does not save an answer it could not show again", () => {
  const {values, storage} = memoryStorage();
  const page = openChat(storage);
  page.saveExchange("Hello", {headline: "No facts"});
  assert.equal(values.has(chatKey), false);
});

test("chat still works when storage is unavailable", () => {
  function blocked() { throw new Error("Storage is unavailable"); }
  const page = openChat({getItem: blocked, setItem: blocked, removeItem: blocked});
  page.saveExchange("Is there a pharmacy?", answer("Pharmacy"));
  assert.equal(page.loadChat().length, 0);
});

test("myFlight still uses tab memory when storage is unavailable", () => {
  function blocked() { throw new Error("Storage is unavailable"); }
  const page = openChat({getItem: blocked, setItem: blocked, removeItem: blocked});
  page.setFlight("HV6491");
  assert.equal(page.myFlight(), "HV6491");
  page.setFlight(null);
  assert.equal(page.myFlight(), null);
});

test("a QR scan is kept with its time and removed from the address", () => {
  const {values, storage} = memoryStorage();
  const addresses = [];
  const page = openChat(storage, {search: "?spot=lounge-2&lang=nl", addresses});
  assert.deepEqual(addresses, ["/?lang=nl"]);
  assert.equal(page.currentSpot().id, "lounge-2");
  assert.equal(page.currentSpot().age, 0);
  values.set("ata.spot", JSON.stringify({id: "lounge-2", t: Date.now() - 45 * 60 * 1000}));
  assert.equal(page.currentSpot().age, 45);
});

test("a day-old, corrupt or unsafe QR scan is forgotten", () => {
  const {values, storage} = memoryStorage();
  const page = openChat(storage, {search: "?spot=<script>"});
  assert.equal(values.has("ata.spot"), false);
  for (const raw of ["{", "null", JSON.stringify({id: "Lounge 2", t: Date.now()}),
                     JSON.stringify({id: "lounge-2", t: Date.now() - day - 1})]) {
    values.set("ata.spot", raw);
    assert.equal(page.currentSpot(), null, raw);
    assert.equal(values.has("ata.spot"), false, raw);
  }
});
