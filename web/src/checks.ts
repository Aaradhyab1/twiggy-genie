export async function checkMcp(): Promise<string> {
  const signUp = await fetch("/api/eval/token", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ diet: "veg", allergens: ["peanut"], city: "Bengaluru", budget: 500 }),
  });
  if (!signUp.ok) throw new Error(`The test token answered with status ${signUp.status}`);
  const { token } = await signUp.json();

  const response = await fetch("/mcp", {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      Accept: "application/json, text/event-stream",
      Authorization: `Bearer ${token}`,
    },
    body: JSON.stringify({
      jsonrpc: "2.0",
      id: 1,
      method: "tools/call",
      params: {
        name: "search_restaurants",
        arguments: { query: "masala dosa" },
      },
    }),
  });
  if (!response.ok) throw new Error(`/mcp answered with status ${response.status}`);

  const results = (await response.json()).result?.structuredContent;
  if (!results) throw new Error("/mcp answered without a tool result");
  return `Found ${results.restaurant_count} restaurants serving masala dosa in Bengaluru.`;
}

// Fails if the reply lands in one go, since that means it was buffered on the way.
export async function checkStreaming(onText: (text: string) => void): Promise<string> {
  const response = await fetch("/api/stream-test");
  if (!response.ok || !response.body) {
    throw new Error(`The stream answered with status ${response.status}`);
  }

  const reader = response.body.pipeThrough(new TextDecoderStream()).getReader();
  let buffer = "";
  let firstTextAt: number | undefined;

  while (true) {
    const { value, done } = await reader.read();
    if (done) throw new Error("The stream ended before the reply was finished");

    buffer += value;
    const events = buffer.split("\n\n");
    buffer = events.pop() ?? "";

    for (const event of events) {
      const data = JSON.parse(event.replace(/^data: /, ""));
      if (data.done) {
        const spread = performance.now() - (firstTextAt ?? performance.now());
        if (spread < 500) throw new Error("The reply arrived all at once, not word by word");
        return `Arrived over ${(spread / 1000).toFixed(1)} seconds.`;
      }
      firstTextAt ??= performance.now();
      onText(data.text);
    }
  }
}
