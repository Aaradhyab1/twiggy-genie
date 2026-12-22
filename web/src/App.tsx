import { useState } from "react";
import { checkMcp, checkStreaming } from "./checks";

type Status = "idle" | "running" | "passed" | "failed";
type Check = { status: Status; detail: string };

const IDLE: Check = { status: "idle", detail: "" };
const LABELS: Record<Status, string> = {
  idle: "Not run",
  running: "Running",
  passed: "Passed",
  failed: "Failed",
};

async function run(check: () => Promise<string>, update: (result: Check) => void) {
  update({ status: "running", detail: "" });
  try {
    update({ status: "passed", detail: await check() });
  } catch (error) {
    update({ status: "failed", detail: error instanceof Error ? error.message : String(error) });
  }
}

export default function App() {
  const [mcp, setMcp] = useState(IDLE);
  const [stream, setStream] = useState(IDLE);
  const [reply, setReply] = useState("");
  const running = mcp.status === "running" || stream.status === "running";

  async function runAll() {
    setReply("");
    await Promise.all([
      run(checkMcp, setMcp),
      run(() => checkStreaming((text) => setReply((current) => current + text)), setStream),
    ]);
  }

  return (
    <main>
      <h1>Twiggy Genie</h1>
      <p>Ordering isn't built yet. This page checks that the hosting works.</p>
      <button onClick={runAll} disabled={running}>
        {running ? "Checking…" : "Run the checks"}
      </button>
      <ul>
        <Row name="React page" check={{ status: "passed", detail: "You're looking at it." }} />
        <Row name="MCP server at /mcp" check={mcp} />
        <Row name="Streaming reply" check={stream} text={reply} />
      </ul>
    </main>
  );
}

function Row({ name, check, text }: { name: string; check: Check; text?: string }) {
  return (
    <li>
      <div className="row">
        <h2>{name}</h2>
        <span className={check.status} role="status">
          {LABELS[check.status]}
        </span>
      </div>
      {text && <p>{text}</p>}
      {check.detail && <p className="detail">{check.detail}</p>}
    </li>
  );
}
