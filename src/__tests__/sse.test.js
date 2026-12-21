import { parseSse } from "../services/aiApi";

describe("parseSse", () => {
  it("separa eventos completos e devolve o resto", () => {
    const buf = 'event: stage\ndata: {"name":"generating"}\n\nevent: delta\ndata: {"text":"Olá"}\n\nevent: delta\ndata: {"te';
    const [events, rest] = parseSse(buf);
    expect(events).toEqual([["stage", { name: "generating" }], ["delta", { text: "Olá" }]]);
    expect(rest).toBe('event: delta\ndata: {"te');
  });
  it("ignora blocos inválidos sem quebrar", () => {
    const [events] = parseSse('event: x\ndata: nao-json\n\nevent: done\ndata: {"cached":true}\n\n');
    expect(events).toEqual([["done", { cached: true }]]);
  });
});
