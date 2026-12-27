import { type FormEvent, useEffect, useRef, useState } from "react";
import {
  api,
  type Cart,
  chat,
  type ChatEvent,
  type Message,
  messageOf,
  rupees,
  type User,
} from "../api";
import { DishCards } from "./DishCards";
import { Genie, GenieFace } from "./Genie";
import { Icon } from "./Icon";
import { Picker } from "./Picker";
import { Plate } from "./Plate";
import { ALLERGENS, DIETS } from "./ProfileForm";
import { ToolTrace } from "./ToolTrace";
import { canListen, listen, type Listening, speak, stopSpeaking } from "../voice";

const IDEAS = [
  "Something spicy under ₹300 in 30 minutes",
  "Kuch halka khana hai, ₹250 ke andar",
  "Order a masala dosa for me",
];
const FOLLOW_UPS = ["Something cheaper", "Thoda aur spicy", "What's in my cart?"];

const VOICE_PROBLEMS: Record<string, string> = {
  unsure: "Genie may have missed some of that. Finish it here and send it, or press Speak to try again.",
  "not-allowed":
    "Your browser is blocking the microphone. Allow it with the icon next to the web address, then try again.",
  "audio-capture": "No microphone found. Plug one in or check your sound settings.",
  network: "Your browser's speech service can't be reached. Check your connection, or type instead.",
};

function withEvent(message: Message, event: ChatEvent): Message {
  switch (event.type) {
    case "text":
      return { ...message, text: message.text + event.text };
    case "error":
      return { ...message, text: [message.text, event.message].filter(Boolean).join("\n\n") };
    case "tool": {
      const { id, name, arguments: given } = event;
      // Whatever Genie says after using a tool starts a new paragraph.
      const text = message.text && `${message.text.trimEnd()}\n\n`;
      return { ...message, text, tools: [...message.tools, { id, name, arguments: given }] };
    }
    case "tool_result":
      return {
        ...message,
        tools: message.tools.map((tool) =>
          tool.id === event.id ? { ...tool, ok: event.ok, result: event.result } : tool,
        ),
      };
    default:
      return message;
  }
}

/** The label for a one-tap yes, when Genie is waiting for one. */
function yesButton(message: Message | undefined) {
  const last = message?.tools.at(-1);
  if (last?.name === "preview_order" && last.ok) return "Yes, place it";
  if (last?.name === "place_order" && last.ok === false && String(last.result).includes("second time"))
    return "Yes, I'm sure";
}

function RichText({ text }: { text: string }) {
  return (
    <p className="text">
      {text
        .trim()
        .split("**")
        .map((part, index) => (index % 2 ? <strong key={index}>{part}</strong> : part))}
    </p>
  );
}

type Props = {
  user: User;
  cart: Cart | undefined;
  onCart: (cart: Cart) => void;
  onEvent: (event: ChatEvent, tool?: string) => void;
  onEditProfile: () => void;
};

export function Chat({ user, cart, onCart, onEvent, onEditProfile }: Props) {
  const [messages, setMessages] = useState<Message[]>([]);
  const [draft, setDraft] = useState("");
  const [busy, setBusy] = useState(false);
  const [listening, setListening] = useState<Listening>();
  const [browsing, setBrowsing] = useState(false);
  const [voiceError, setVoiceError] = useState("");
  const log = useRef<HTMLDivElement>(null);
  const picking = !messages.length || browsing;
  const waitingForYes = !busy && !picking && !!cart?.items.length && yesButton(messages.at(-1));

  useEffect(() => {
    api.messages().then(setMessages, () => {});
  }, []);

  // Turns the microphone off when leaving the page.
  useEffect(() => () => listening?.cancel(), [listening]);
  useEffect(() => stopSpeaking, []);

  useEffect(() => {
    log.current?.scrollTo({ top: log.current.scrollHeight });
  }, [messages, picking, busy]);

  async function send(text: string, spoken = false) {
    if (!text.trim() || busy) return;
    stopSpeaking();
    setDraft("");
    setBrowsing(false);
    setBusy(true);
    let reply: Message = { role: "assistant", text: "", tools: [] };
    const show = (event: ChatEvent) => {
      reply = withEvent(reply, event);
      setMessages((current) => [...current.slice(0, -1), reply]);
    };
    setMessages((current) => [...current, { role: "user", text: text.trim(), tools: [] }, reply]);
    try {
      for await (const event of chat(text.trim())) {
        show(event);
        const tool = "id" in event ? reply.tools.find(({ id }) => id === event.id) : undefined;
        onEvent(event, tool?.name);
      }
      if (spoken) speak(reply.text);
    } catch (problem) {
      show({ type: "error", message: messageOf(problem) });
    } finally {
      setBusy(false);
    }
  }

  async function talk() {
    if (listening) return listening.finish();
    setVoiceError("");
    setDraft("");
    const current = listen(setDraft);
    setListening(current);
    try {
      const heard = await current.heard;
      if (heard) send(heard, true);
    } catch (reason) {
      setVoiceError(
        VOICE_PROBLEMS[String(reason)] ?? "Genie couldn't hear you. Try again, or type instead.",
      );
    } finally {
      setListening(undefined);
    }
  }

  async function startOver() {
    await api.clearChat();
    setMessages([]);
    setBrowsing(false);
  }

  function submit(event: FormEvent) {
    event.preventDefault();
    if (listening) listening.finish();
    else send(draft);
  }

  const composer = (
    <form className="composer" onSubmit={submit}>
      <input
        aria-label="Message to Genie"
        placeholder={
          listening
            ? "Listening…"
            : picking
              ? "Kuch spicy, under ₹300…"
              : "Tell Genie what you want"
        }
        maxLength={1000}
        value={draft}
        onChange={(event) => {
          // Typing takes over from talking.
          listening?.cancel();
          setDraft(event.target.value);
        }}
      />
      {canListen && (
        <button type="button" className="speak" disabled={busy} aria-pressed={!!listening} onClick={talk}>
          <Icon name="mic" />
          {listening ? "Done" : "Speak"}
        </button>
      )}
      <button className="primary" disabled={busy || !draft.trim()}>
        {picking ? "Ask Genie" : "Send"}
        <Icon name="send" />
      </button>
    </form>
  );
  const problem = voiceError && (
    <p className="error" role="alert">
      {voiceError}
    </p>
  );
  const links = messages.length > 0 && !busy && (
    <div className="chat-links">
      <button className="link" onClick={() => setBrowsing(!browsing)}>
        {browsing ? "Back to chat" : "Browse dishes"}
      </button>
      <button className="link" onClick={startOver}>
        Clear chat
      </button>
    </div>
  );

  if (picking) {
    const avoids = user.allergens.map((allergen) => ALLERGENS[allergen].toLowerCase());
    return (
      <section className="opening" aria-label="Choose or ask Genie">
        <div className="hero">
          <div className="ask">
            {links}
            <h2>What do you feel like eating?</h2>
            {composer}
            {problem}
            <div className="ideas" role="group" aria-label="Try asking">
              {IDEAS.map((idea) => (
                <button key={idea} disabled={busy} onClick={() => send(idea)}>
                  {idea}
                </button>
              ))}
            </div>
            <div className="rules">
              Genie sticks to
              <span>{DIETS[user.diet]}</span>
              {avoids.map((avoid) => (
                <span key={avoid}>No {avoid}</span>
              ))}
              {user.budget && <span>Usually up to {rupees(user.budget)}</span>}
              <span>{user.city}</span>
              <button className="link" onClick={onEditProfile}>
                Change
              </button>
            </div>
          </div>
          <div className="scene" aria-hidden="true">
            <Plate dish="Veg Dum Biryani" />
            <Plate dish="Masala Dosa" />
            <Plate dish="Gulab Jamun" />
            <Genie />
          </div>
        </div>
        {/* A new profile can change every dish shown. */}
        <Picker key={JSON.stringify(user)} cart={cart} onCart={onCart} />
      </section>
    );
  }

  const followUps = !busy && !waitingForYes && messages.at(-1)?.role === "assistant";
  return (
    <section className="chat" aria-label="Chat with Genie">
      <header>
        <GenieFace />
        <h2>Genie</h2>
        {links}
      </header>
      <div className="log" role="log" aria-busy={busy} ref={log}>
        {messages.map((message, index) => (
          <article key={index} className={message.role}>
            {message.role === "assistant" && <GenieFace />}
            <div className="said">
              {message.tools.length > 0 && (
                <div className="tools">
                  {message.tools.map((call) => (
                    <ToolTrace key={call.id} call={call} />
                  ))}
                </div>
              )}
              {message.text.trim() && <RichText text={message.text} />}
              {message.role === "assistant" && <DishCards message={message} />}
              {busy && index === messages.length - 1 && !message.text.trim() && (
                <p className="thinking">Genie is on it</p>
              )}
              {waitingForYes && index === messages.length - 1 && (
                <button className="primary yes" onClick={() => send("Yes")}>
                  <Icon name="check" />
                  {waitingForYes}
                </button>
              )}
            </div>
          </article>
        ))}
      </div>
      {followUps && (
        <div className="ideas" role="group" aria-label="Ask next">
          {FOLLOW_UPS.map((idea) => (
            <button key={idea} onClick={() => send(idea)}>
              {idea}
            </button>
          ))}
        </div>
      )}
      {composer}
      {problem}
    </section>
  );
}
