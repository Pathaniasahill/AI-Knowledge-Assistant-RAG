import { z } from "zod";
import { ReadinessStatus } from "../types/enums.generated";

const readinessSchema = z.object({
  status: z.enum(ReadinessStatus),
  checks: z.record(z.string(), z.boolean()),
});

export type SystemHealth =
  | { connected: true; ready: boolean; checks: Record<string, boolean> }
  | { connected: false; ready: false; checks: Record<string, never> };

export async function checkSystem(baseUrl: string): Promise<SystemHealth> {
  try {
    const response = await fetch(`${baseUrl.replace(/\/$/, "")}/ready`, {
      cache: "no-store",
      signal: AbortSignal.timeout(7000),
    });
    if (response.status !== 200 && response.status !== 503) {
      throw new Error("Unexpected readiness response");
    }
    const result = readinessSchema.parse(await response.json());
    const ready =
      response.ok &&
      result.status === ReadinessStatus.READY &&
      Object.keys(result.checks).length > 0 &&
      Object.values(result.checks).every(Boolean);
    return { connected: true, ready, checks: result.checks };
  } catch {
    return { connected: false, ready: false, checks: {} };
  }
}
