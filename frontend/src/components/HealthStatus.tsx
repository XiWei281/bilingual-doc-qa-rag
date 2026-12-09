"use client";

import { useEffect, useState } from "react";
import { getHealth } from "@/lib/api";
import { strings } from "@/lib/strings";

type State = "checking" | "ok" | "down";

export default function HealthStatus() {
  const [state, setState] = useState<State>("checking");

  useEffect(() => {
    getHealth()
      .then((h) => setState(h.status === "ok" ? "ok" : "down"))
      .catch(() => setState("down"));
  }, []);

  return (
    <section className="card">
      <h2>{strings.health.title}</h2>
      <p className={`status status-${state}`}>{strings.health[state]}</p>
    </section>
  );
}
