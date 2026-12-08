import { afterEach, describe, expect, it, vi } from "vitest";
import { checkSystem } from "../lib/system-health";

afterEach(() => vi.unstubAllGlobals());

describe("infrastructure status", () => {
  it("reports ready only for a valid successful readiness response", async () => {
    const mock = vi.fn().mockResolvedValue(Response.json({ status: "ready", checks: { postgres: true, redis: true } }));
    vi.stubGlobal("fetch", mock);
    expect((await checkSystem("http://backend:8000/")).ready).toBe(true);
    expect(mock.mock.calls[0][0]).toBe("http://backend:8000/ready");
  });

  it("keeps failed dependency checks visible on a 503", async () => {
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(Response.json({ status: "unavailable", checks: { qdrant: false } }, { status: 503 })));
    expect(await checkSystem("http://backend:8000")).toEqual({ connected: true, ready: false, checks: { qdrant: false } });
  });

  it.each(["invalid", { status: "ready", checks: {} }, { status: "ready", checks: { postgres: false } }])("never declares a malformed or incomplete response ready", async (body) => {
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(Response.json(body)));
    expect((await checkSystem("http://backend:8000")).ready).toBe(false);
  });

  it("reports an unavailable backend without inventing service checks", async () => {
    vi.stubGlobal("fetch", vi.fn().mockRejectedValue(new Error("Offline")));
    expect(await checkSystem("http://backend:8000")).toEqual({ connected: false, ready: false, checks: {} });
  });
});
