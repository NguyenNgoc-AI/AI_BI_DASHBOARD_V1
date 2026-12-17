import test from "node:test";
import assert from "node:assert/strict";
import { chatPayload, resetChat } from "../core.mjs";

test("SQL payload stays unchanged while chat can follow up", () => {
  const memory = { metric: "total_revenue" };
  assert.deepEqual(chatPayload("sql", [], "q", memory), { rows: [], question: "q" });
  assert.equal(chatPayload("query", [], "q", memory).memory, memory);
});

test("reset invalidates pending replies and clears memory", () => {
  const state = { messages: ["old"], chatMemory: { metric: "cac" } };
  const before = state.messages;
  resetChat(state);
  assert.notEqual(state.messages, before);
  assert.deepEqual(state.messages, []);
  assert.equal(state.chatMemory, null);
});
