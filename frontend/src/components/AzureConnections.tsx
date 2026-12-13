import { useEffect, useState } from "react";
import {
  Check,
  ChevronDown,
  ChevronRight,
  CircleAlert,
  Clock3,
  ExternalLink,
  Eye,
  EyeOff,
  HelpCircle,
  KeyRound,
  LoaderCircle,
  RefreshCw,
  ShieldCheck,
  Trash2,
} from "lucide-react";
import { api } from "../lib/api";
import { Badge, Button } from "./ui";

type Connection = {
  id: string;
  name: string;
  organization: string;
  project: string;
  url: string;
  connected: boolean;
  health: string;
  checkedAt: string | null;
};

export default function AzureConnections({
  onChanged,
}: {
  onChanged?: () => Promise<void>;
}) {
  const [connections, setConnections] = useState<Connection[]>([]);
  const [tokens, setTokens] = useState<Record<string, string>>({});
  const [showTokens, setShowTokens] = useState<Record<string, boolean>>({});
  const [busy, setBusy] = useState("");
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");
  const [guideOpen, setGuideOpen] = useState(false);

  const load = async () => setConnections(await api<Connection[]>("/azure"));

  useEffect(() => {
    void load().catch((e: Error) => setError(e.message));
  }, []);

  async function act(id: string, action: "save" | "check" | "disconnect") {
    setBusy(id);
    setError("");
    setMessage("");
    try {
      if (action === "save") {
        await api(`/azure/${id}`, {
          method: "PUT",
          body: JSON.stringify({ token: tokens[id] || "" }),
        });
        setTokens((previous) => ({ ...previous, [id]: "" }));
        setMessage("PAT saved securely. Click Check access to verify connectivity.");
      } else if (action === "check") {
        const result = await api<{ status: string; message: string }>(
          `/azure/${id}/check`,
          { method: "POST" },
        );
        if (result.status === "healthy") {
          setMessage(result.message || "Access verified successfully.");
        } else {
          setError(result.message || "Failed to reach Azure DevOps API.");
        }
      } else {
        await api(`/azure/${id}`, { method: "DELETE" });
        setTokens((previous) => ({ ...previous, [id]: "" }));
        setMessage("Your saved PAT was removed. Existing shared reports are retained.");
      }
      await load();
      await onChanged?.();
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy("");
    }
  }

  function formatTimestamp(isoString: string | null) {
    if (!isoString) return "Never checked";
    const d = new Date(isoString);
    return `${d.toLocaleDateString([], { day: "numeric", month: "short" })}, ${d.toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" })}`;
  }

  return (
    <div id="azure-connections" className="azure-connections-modal">
      {/* Security & Scoping Info Strip */}
      <div className="azure-security-strip">
        <div className="strip-left">
          <span className="strip-icon-badge">
            <ShieldCheck size={18} />
          </span>
          <div>
            <strong>Personal PAT Encryption</strong>
            <p>
              Tokens are stored encrypted per user. Required scope:{" "}
              <code>Work Items → Read</code>.
            </p>
          </div>
        </div>
        <button
          type="button"
          className="guide-toggle-btn"
          onClick={() => setGuideOpen(!guideOpen)}
          aria-expanded={guideOpen}
        >
          <HelpCircle size={14} />
          <span>Where do I get my PAT?</span>
          {guideOpen ? <ChevronDown size={14} /> : <ChevronRight size={14} />}
        </button>
      </div>

      {/* Expandable Step-by-Step PAT Guide */}
      {guideOpen && (
        <div className="pat-guide-accordion">
          <div className="guide-steps-row">
            <div className="guide-step">
              <span className="step-num">1</span>
              <span>Open your Azure DevOps portal link below</span>
            </div>
            <div className="guide-step">
              <span className="step-num">2</span>
              <span>User Settings (top right) → Personal Access Tokens</span>
            </div>
            <div className="guide-step">
              <span className="step-num">3</span>
              <span>Create New Token with <strong>Work Items → Read</strong></span>
            </div>
            <div className="guide-step">
              <span className="step-num">4</span>
              <span>Copy token, paste below, and click Check access</span>
            </div>
          </div>
          <a
            href="https://learn.microsoft.com/en-us/azure/devops/organizations/accounts/use-personal-access-tokens-to-authenticate?view=azure-devops"
            target="_blank"
            rel="noreferrer"
            className="guide-ext-link"
          >
            Microsoft’s Official PAT Documentation <ExternalLink size={12} />
          </a>
        </div>
      )}

      {/* Dynamic Feedback Banners */}
      {error && (
        <div className="azure-feedback-banner error" role="alert">
          <CircleAlert size={16} />
          <span>{error}</span>
        </div>
      )}
      {message && (
        <div className="azure-feedback-banner success" role="status">
          <Check size={16} />
          <span>{message}</span>
        </div>
      )}

      {/* Two Dedicated Side-by-Side Project Cards */}
      <div className="azure-account-grid">
        {connections.map((connection) => {
          const isMB = connection.id === "mb" || connection.name.toLowerCase().includes("mediabox");
          const isBusy = busy === connection.id;
          const tokenVal = tokens[connection.id] || "";
          const isShow = Boolean(showTokens[connection.id]);

          return (
            <article
              className={`azure-account-card ${isMB ? "theme-mb" : "theme-df"}`}
              key={connection.id}
            >
              {/* Card Header */}
              <div className="account-card-header">
                <div className="account-brand-group">
                  <span className={`brand-glyph-box ${isMB ? "purple" : "emerald"}`}>
                    {isMB ? "MB" : "DF"}
                  </span>
                  <div>
                    <h3 className="account-title">{connection.name}</h3>
                    <a
                      href={connection.url}
                      target="_blank"
                      rel="noreferrer"
                      className="account-slug-link"
                      title="Open project in dev.azure.com"
                    >
                      <span>
                        {connection.organization} / {connection.project}
                      </span>
                      <ExternalLink size={11} />
                    </a>
                  </div>
                </div>

                <Badge tone={connection.health === "healthy" ? "green" : "neutral"}>
                  {connection.health === "healthy" ? (
                    <span className="badge-with-dot">
                      <span className="pulse-dot green" />
                      Access verified
                    </span>
                  ) : connection.connected ? (
                    "PAT saved"
                  ) : (
                    "Not connected"
                  )}
                </Badge>
              </div>

              {/* Token Form */}
              <form
                className="account-form-stack"
                onSubmit={(event) => {
                  event.preventDefault();
                  void act(connection.id, "save");
                }}
              >
                <div className="token-field-group">
                  <label htmlFor={`pat-${connection.id}`} className="field-label-small">
                    {connection.connected ? "Update Personal Access Token" : "Enter Personal Access Token"}
                  </label>
                  <div className="token-input-wrap">
                    <KeyRound size={15} className="token-key-icon" />
                    <input
                      id={`pat-${connection.id}`}
                      name={`pat-${connection.id}`}
                      type={isShow ? "text" : "password"}
                      autoComplete="new-password"
                      spellCheck={false}
                      value={tokenVal}
                      onChange={(event) =>
                        setTokens({ ...tokens, [connection.id]: event.target.value })
                      }
                      placeholder={
                        connection.connected
                          ? "Enter a new token to update…"
                          : "Paste 52-character PAT token…"
                      }
                      minLength={20}
                      maxLength={512}
                      required
                      disabled={isBusy}
                    />
                    <button
                      type="button"
                      className="token-eye-btn"
                      aria-label={isShow ? "Hide token" : "Show token"}
                      onClick={() =>
                        setShowTokens({
                          ...showTokens,
                          [connection.id]: !isShow,
                        })
                      }
                    >
                      {isShow ? <EyeOff size={15} /> : <Eye size={15} />}
                    </button>
                  </div>
                </div>

                {/* Actions Button Row */}
                <div className="account-card-actions">
                  <Button
                    type="submit"
                    variant={tokenVal ? "primary" : "secondary"}
                    disabled={isBusy || !tokenVal}
                  >
                    {isBusy ? (
                      <>
                        <LoaderCircle size={14} className="spinning" />
                        <span>Saving…</span>
                      </>
                    ) : (
                      <span>{connection.connected ? "Save Token" : "Save PAT"}</span>
                    )}
                  </Button>

                  {connection.connected && (
                    <>
                      <Button
                        type="button"
                        variant="secondary"
                        disabled={isBusy}
                        onClick={() => void act(connection.id, "check")}
                        title="Ping Azure DevOps API to verify PAT permissions"
                      >
                        <RefreshCw size={13} className={isBusy ? "spinning" : ""} />
                        <span>Check access</span>
                      </Button>

                      <Button
                        type="button"
                        variant="ghost"
                        className="disconnect-btn"
                        disabled={isBusy}
                        onClick={() => void act(connection.id, "disconnect")}
                        title="Remove saved PAT from session"
                      >
                        <Trash2 size={13} />
                        <span>Disconnect</span>
                      </Button>
                    </>
                  )}
                </div>
              </form>

              {/* Timestamp Footer */}
              <div className="account-card-footer">
                <Clock3 size={12} className="footer-clock-icon" />
                <span>
                  {connection.checkedAt
                    ? `Last health check: ${formatTimestamp(connection.checkedAt)}`
                    : "Access has not been verified yet."}
                </span>
              </div>
            </article>
          );
        })}
      </div>

      {/* Bottom Sync Guidance Strip */}
      <div className="azure-sync-guidance">
        <p>
          Saving and checking PAT tokens verifies connectivity without importing data.
          To refresh work items and sprints, visit <strong>Stage 03 (Azure DevOps)</strong> and click <strong>Pull data</strong>.
        </p>
      </div>
    </div>
  );
}
