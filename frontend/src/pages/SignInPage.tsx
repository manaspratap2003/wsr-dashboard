import { useState } from "react";
import {
  ArrowRight,
  Eye,
  EyeOff,
  LockKeyhole,
  Mail,
  Moon,
  ShieldCheck,
  Sun,
  LoaderCircle,
} from "lucide-react";
import { Brand, Button } from "../components/ui";
import PS5Background from "../components/PS5Background";
import { useWorkspace } from "../lib/store";

export default function SignInPage() {
  const { theme, login, authConfig } = useWorkspace();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [showPassword, setShowPassword] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState(
    new URLSearchParams(location.search).has("auth_error")
      ? "Company sign-in failed. Try again or use your email."
      : "",
  );

  async function signIn() {
    setBusy(true);
    setError("");
    try {
      await login(email, password);
    } catch (error) {
      setError(
        error instanceof Error
          ? error.message
          : "Sign-in failed. Please try again.",
      );
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="sign-in-page">
      <PS5Background />

      {/* Top Floating Bar */}
      <header className="sign-in-header">
        <Brand />
        <div className="header-right-actions">
          <button
            type="button"
            className="theme-toggle-pill"
            aria-label={`Switch to ${theme.resolved === "dark" ? "light" : "dark"} mode`}
            onClick={() =>
              theme.setPreference(theme.resolved === "dark" ? "light" : "dark")
            }
          >
            {theme.resolved === "dark" ? <Moon size={16} /> : <Sun size={16} />}
            <span>{theme.resolved === "dark" ? "Dark mode" : "Light mode"}</span>
          </button>
        </div>
      </header>

      {/* Centered Glassmorphic Login Card */}
      <main className="sign-in-main">
        <section className="sign-in-card" aria-labelledby="sign-in-title">
          <div className="sign-in-card-glow" aria-hidden="true" />

          <div className="sign-in-emblem-wrap">
            <span className="sign-in-emblem">
              <LockKeyhole size={22} />
            </span>
            <div className="sign-in-eyebrow">5FLOW TRANSFORMATION PLATFORM</div>
          </div>

          <h1 id="sign-in-title" className="sign-in-title">Welcome to 5Flow</h1>
          <p className="sign-in-subtitle">
            Sign in to access Dragonfly & MediaBox weekly reporting.
          </p>

          {/* Company SSO Action */}
          <div className="sso-section">
            <Button
              variant="secondary"
              className="sso-button full-width"
              disabled={!authConfig.ssoEnabled || busy}
              title={
                authConfig.ssoEnabled
                  ? "Sign in with your company account"
                  : "Company SSO has not been configured"
              }
              onClick={() => {
                window.location.href = "/api/auth/sso/login";
              }}
            >
              <span className="microsoft-icon" aria-hidden="true">
                <i />
                <i />
                <i />
                <i />
              </span>
              <span>Continue with company SSO</span>
              <ArrowRight size={14} className="sso-arrow" />
            </Button>
            {!authConfig.ssoEnabled && (
              <span className="sso-subtext">
                Company SSO ready for Azure AD setup.
              </span>
            )}
          </div>

          <div className="auth-divider">
            <span className="divider-line" />
            <span className="divider-label">or sign in with email</span>
            <span className="divider-line" />
          </div>

          {/* Form */}
          <form
            className="sign-in-form"
            onSubmit={(event) => {
              event.preventDefault();
              void signIn();
            }}
          >
            <div className="form-field-group">
              <label htmlFor="work-email" className="field-label">
                Work email
              </label>
              <div className="input-with-icon">
                <Mail size={16} className="field-icon" />
                <input
                  id="work-email"
                  type="email"
                  autoComplete="username"
                  required
                  placeholder="you@company.com"
                  value={email}
                  onChange={(event) => setEmail(event.target.value)}
                />
              </div>
            </div>

            <div className="form-field-group">
              <label htmlFor="work-password" className="field-label">
                Password
              </label>
              <div className="input-with-icon">
                <LockKeyhole size={16} className="field-icon" />
                <input
                  id="work-password"
                  type={showPassword ? "text" : "password"}
                  autoComplete="current-password"
                  required
                  minLength={8}
                  placeholder="Enter your password"
                  value={password}
                  onChange={(event) => setPassword(event.target.value)}
                />
                <button
                  type="button"
                  className="password-toggle-btn"
                  aria-label={showPassword ? "Hide password" : "Show password"}
                  onClick={() => setShowPassword(!showPassword)}
                >
                  {showPassword ? <EyeOff size={16} /> : <Eye size={16} />}
                </button>
              </div>
            </div>

            {error && (
              <div className="sign-in-error-banner" role="alert">
                <p>{error}</p>
              </div>
            )}

            <Button
              className="sign-in-submit-btn"
              type="submit"
              disabled={busy}
            >
              {busy ? (
                <>
                  <LoaderCircle size={16} className="spinning" />
                  <span>Signing in…</span>
                </>
              ) : (
                <>
                  <span>Sign in to Workspace</span>
                  <ArrowRight size={16} />
                </>
              )}
            </Button>
          </form>

          {/* Enterprise Protection Badge */}
          <div className="auth-disclosure">
            <ShieldCheck size={15} className="shield-icon" />
            <span>
              Protected by server-side PostgreSQL sessions & encrypted PAT storage.
            </span>
          </div>
        </section>
      </main>

      <footer className="sign-in-footer">
        <span>5Flow Transformation Program</span>
        <span className="dot-sep">·</span>
        <span>Weekly Reporting Workspace</span>
      </footer>
    </div>
  );
}
