import { NextResponse } from "next/server";
import { checkSystem } from "@/lib/system-health";

export const dynamic = "force-dynamic";

export async function GET() {
  const result = await checkSystem(process.env.BACKEND_INTERNAL_URL ?? "http://localhost:8000");
  return NextResponse.json(result, { headers: { "Cache-Control": "no-store" } });
}
