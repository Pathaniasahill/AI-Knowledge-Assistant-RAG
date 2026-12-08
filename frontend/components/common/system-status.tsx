"use client";

import { useState } from "react";
import { CircleCheck, CircleDashed, RefreshCw } from "lucide-react";
import { Button } from "@/components/ui/button";
import type { SystemHealth } from "@/lib/system-health";

export function SystemStatus() {
  const [health, setHealth] = useState<SystemHealth | null>(null);
  const [loading, setLoading] = useState(false);
  const [failed, setFailed] = useState(false);

  async function refresh() {
    setLoading(true);
    setFailed(false);
    try {
      const response = await fetch("/api/system", { cache: "no-store" });
      if (!response.ok) throw new Error("Health check failed");
      setHealth((await response.json()) as SystemHealth);
    } catch {
      setFailed(true);
      setHealth(null);
    } finally {
      setLoading(false);
    }
  }

  return (
    <section className="system-panel" aria-labelledby="system-title">
      <div className="system-heading">
        <div>
          <span className="eyebrow">DEVELOPMENT ENVIRONMENT</span>
          <h2 id="system-title">Built on a solid foundation.</h2>
        </div>
        <Button variant="outline" onClick={refresh} disabled={loading}>
          <RefreshCw size={15} className={loading ? "animate-spin" : ""} />
          {loading ? "Checking…" : "Check system"}
        </Button>
      </div>
      <p className="system-description" role="status" aria-live="polite">
        {failed
          ? "Could not check the system. Try again in a moment."
          : !health
            ? "Run a live check of the API and its connected infrastructure."
            : health.ready
              ? "The API and all infrastructure services are responding."
              : health.connected
                ? "The API is responding. Some infrastructure services need attention."
                : "The API is unavailable. Start the backend and check your environment configuration."}
      </p>
      <div className="service-grid">
        {["postgres", "redis", "qdrant", "minio"].map((name) => {
          const available = health?.connected ? health.checks[name] : undefined;
          const Icon = available ? CircleCheck : CircleDashed;
          return (
            <div className="service" key={name}>
              <Icon size={18} className={available ? "text-primary" : "text-muted-foreground"} />
              <span>{name === "postgres" ? "PostgreSQL" : name === "minio" ? "MinIO" : name === "qdrant" ? "Qdrant" : "Redis"}</span>
              <small>{available === undefined ? "Not checked" : available ? "Connected" : "Unavailable"}</small>
            </div>
          );
        })}
      </div>
    </section>
  );
}
