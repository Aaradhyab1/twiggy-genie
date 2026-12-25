import { useState } from "react";
import { api, messageOf } from "../api";

function CopyField({ label, value }: { label: string; value: string }) {
  const [copied, setCopied] = useState(false);
  return (
    <label>
      {label}
      <span className="copy">
        <input readOnly value={value} onFocus={(event) => event.target.select()} />
        <button
          type="button"
          onClick={() => navigator.clipboard.writeText(value).then(() => setCopied(true))}
        >
          {copied ? "Copied" : "Copy"}
        </button>
      </span>
    </label>
  );
}

export function ConnectAssistant() {
  const [token, setToken] = useState("");
  const [error, setError] = useState("");

  async function create() {
    try {
      setToken((await api.createToken()).token);
    } catch (problem) {
      setError(messageOf(problem));
    }
  }

  return (
    <div className="stack">
      <p>
        Any assistant that supports MCP and bearer tokens can use your Twiggy account. It shares this
        cart and follows the same diet and allergy rules.
      </p>
      <CopyField label="Server address" value={`${window.location.origin}/mcp`} />
      {token ? (
        <>
          <CopyField label="Token" value={token} />
          <p className="hint">
            Copy it now, because it won't be shown again. It lasts 30 days, and anyone who has it can
            order from your account.
          </p>
        </>
      ) : (
        <button className="primary" onClick={create}>
          Create a token
        </button>
      )}
      {error && (
        <p className="error" role="alert">
          {error}
        </p>
      )}
    </div>
  );
}
