import HealthStatus from "@/components/HealthStatus";
import { strings } from "@/lib/strings";

export default function Home() {
  return (
    <main className="container">
      <h1>{strings.appName}</h1>
      <p className="muted">{strings.appTagline}</p>
      <HealthStatus />
    </main>
  );
}
