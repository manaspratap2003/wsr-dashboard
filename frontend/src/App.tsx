import { lazy, Suspense, useCallback, useEffect, useState } from "react";
import {
  ArrowRight,
  Bell,
  Box,
  CalendarDays,
  Check,
  ChevronDown,
  CircleHelp,
  ExternalLink,
  LayoutDashboard,
  ListChecks,
  LogOut,
  Monitor,
  Moon,
  Presentation,
  Sun,
  Users,
  Plus,
} from "lucide-react";
import { Avatar, Badge, Brand, Button, Modal } from "./components/ui";
import PS5Background from "./components/PS5Background";
import SignInPage from "./pages/SignInPage";
import Overview from "./pages/Overview";
import { useWorkspace } from "./lib/store";
import { checks } from "./data/workspace";
import type { Stage } from "./types";
import type { ThemePreference } from "./lib/theme";
const Sources = lazy(() => import("./pages/Sources"));
const Workstreams = lazy(() => import("./pages/Workstreams"));
const Review = lazy(() => import("./pages/Review"));
const PresentationPage = lazy(() => import("./pages/Presentation"));
const stages = [
  {
    id: "overview",
    title: "Overview",
    hint: "Both workstreams",
    icon: LayoutDashboard,
  },
  { id: "workstreams", title: "Teams", hint: "Workstream roster", icon: Users },
  {
    id: "sources",
    title: "Azure DevOps",
    hint: "DragonFly & MediaBox",
    icon: Box,
  },
  { id: "review", title: "Review", hint: "Confirm & notes", icon: ListChecks },
  {
    id: "presentation",
    title: "WSR Presentation",
    hint: "Deck & PPT Export",
    icon: Presentation,
  },
] as const;
export default function App() {
  const { session, authLoading } = useWorkspace();
  if (authLoading)
    return (
      <div className="page-loading" role="status">
        Opening your workspace…
      </div>
    );
  return session ? <WorkspaceApp /> : <SignInPage />;
}

function WorkspaceApp() {
  const {
    theme,
    data,
    stage,
    navigate,
    toast,
    session,
    logout,
    changePeriod,
    createPeriod,
  } = useWorkspace();
  const [periodOpen, setPeriodOpen] = useState(false);
  const [newPeriod, setNewPeriod] = useState("");
  const [periodError, setPeriodError] = useState("");
  const closePeriod = useCallback(() => {
    setPeriodOpen(false);
    setNewPeriod("");
    setPeriodError("");
  }, []);
  const [appearanceOpen, setAppearanceOpen] = useState(false);
  const [helpOpen, setHelpOpen] = useState(false);
  const [notifications, setNotifications] = useState(false);
  const [profileOpen, setProfileOpen] = useState(false);
  useEffect(() => {
    const closeMenus = (event: KeyboardEvent) => {
      if (event.key === "Escape") {
        setAppearanceOpen(false);
        setNotifications(false);
        setProfileOpen(false);
      }
    };
    window.addEventListener("keydown", closeMenus);
    return () => window.removeEventListener("keydown", closeMenus);
  }, []);
  const closeHelp = useCallback(() => setHelpOpen(false), []);
  const remaining = checks.filter((c) => !data.resolved.includes(c.id));
  const go = (next: Stage) => {
    navigate(next);
    setNotifications(false);
    setProfileOpen(false);
    setAppearanceOpen(false);
  };
  return (
    <div className="app-shell">
      <PS5Background />
      <a className="skip-link" href="#main-content">
        Skip to content
      </a>
      <header className="app-header">
        <div className="header-inner">
          <button
            className="brand-button"
            onClick={() => go("overview")}
            aria-label="5Flow home"
          >
            <Brand />
          </button>
          <span className="header-divider" />
          <span className="workspace-name">Transformation program</span>
          <div className="header-actions">
            <span className="preview-tag">
              <span />
              {data.dataKind === "sample"
                ? "Sample data"
                : data.dataKind === "live"
                  ? "Saved source data"
                  : "Awaiting first pull"}
            </span>
            <div className="popover-anchor">
              <button
                className="icon-button appearance-button"
                aria-label="Appearance"
                aria-expanded={appearanceOpen}
                onClick={() => {
                  setAppearanceOpen(!appearanceOpen);
                  setNotifications(false);
                  setProfileOpen(false);
                }}
              >
                {theme.resolved === "dark" ? (
                  <Moon size={18} />
                ) : (
                  <Sun size={18} />
                )}
              </button>
              {appearanceOpen && (
                <div className="popover appearance-popover">
                  <h3>Appearance</h3>
                  <p>Choose what feels right.</p>
                  <div className="appearance-options">
                    {(
                      [
                        { value: "light", label: "Light", icon: Sun },
                        { value: "dark", label: "Dark", icon: Moon },
                        { value: "system", label: "System", icon: Monitor },
                      ] as const
                    ).map((option) => (
                      <button
                        key={option.value}
                        aria-pressed={theme.preference === option.value}
                        className={
                          theme.preference === option.value ? "selected" : ""
                        }
                        onClick={() =>
                          theme.setPreference(option.value as ThemePreference)
                        }
                      >
                        <option.icon size={20} />
                        <span>{option.label}</span>
                        {theme.preference === option.value && (
                          <Check size={12} />
                        )}
                      </button>
                    ))}
                  </div>
                  <div className="popover-bottom">
                    Your preference is saved on this device.
                  </div>
                </div>
              )}
            </div>
            <button
              className="icon-button help-button"
              onClick={() => {
                setHelpOpen(true);
                setAppearanceOpen(false);
              }}
              aria-label="Help and information"
            >
              <CircleHelp size={18} />
            </button>
            <div className="popover-anchor">
              <button
                className="icon-button notification-button"
                aria-label="Notifications"
                aria-expanded={notifications}
                onClick={() => {
                  setNotifications(!notifications);
                  setProfileOpen(false);
                  setAppearanceOpen(false);
                }}
              >
                <Bell size={18} />
                {remaining.length > 0 && <span className="notification-dot" />}
              </button>
              {notifications && (
                <div className="popover notification-popover">
                  <div className="notification-popover-header">
                    <h3>Report updates</h3>
                    <Badge tone={remaining.length ? "orange" : "green"}>
                      {remaining.length ? `${remaining.length} open` : "Clear"}
                    </Badge>
                  </div>
                  <p className="notification-popover-desc">
                    {remaining.length
                      ? "A couple of details need your attention."
                      : "You’re all caught up for this week."}
                  </p>
                  <div className="notification-items-list">
                    {remaining.map((c) => (
                      <button
                        key={c.id}
                        className="notification-item-row"
                        onClick={() => go("review")}
                      >
                        <span className={`little-dot ${c.color}`} />
                        <span className="notification-title">{c.title}</span>
                        <ArrowRight size={13} className="notification-arrow" />
                      </button>
                    ))}
                  </div>
                  <div className="popover-bottom">
                    Workspace notifications · Synced with Azure DevOps
                  </div>
                </div>
              )}
            </div>
            <span className="header-action-divider" />
            {session ? (
              <div className="popover-anchor">
                <button
                  className="profile-button"
                  aria-label="Your profile"
                  onClick={() => {
                    setProfileOpen(!profileOpen);
                    setNotifications(false);
                    setAppearanceOpen(false);
                  }}
                >
                  <Avatar name={session.name} />
                </button>
                {profileOpen && (
                  <div className="popover profile-popover">
                    <strong>{session.name}</strong>
                    <p>{session.email}</p>
                    <Badge tone="blue">
                      {session.method === "sso"
                        ? "Company SSO"
                        : "Email sign-in"}
                    </Badge>
                    <button
                      onClick={() => {
                        void logout();
                        setProfileOpen(false);
                      }}
                    >
                      <LogOut size={15} />
                      Sign out
                    </button>
                  </div>
                )}
              </div>
            ) : null}
          </div>
        </div>
      </header>
      <div className="workspace-top">
        <div className="workspace-top-inner">
          <nav className="stage-nav" aria-label="Reporting stages">
            {stages.map((s, i) => (
              <button
                key={s.id}
                onClick={() => go(s.id)}
                className={`stage-tab ${stage === s.id ? "active" : ""}`}
                aria-current={stage === s.id ? "step" : undefined}
              >
                <span className="stage-number">
                  {String(i + 1).padStart(2, "0")}
                </span>
                <s.icon className="stage-mobile-icon" size={15} />
                <span className="stage-label">
                  <span>{s.title}</span>
                  <small>{s.hint}</small>
                </span>
                {s.id === "review" && remaining.length > 0 && (
                  <span className="nav-count">{remaining.length}</span>
                )}
              </button>
            ))}
          </nav>
          <div className="period-picker">
            <CalendarDays size={15} />
            <select
              aria-label="Reporting week"
              value={data.period}
              onChange={(e) => {
                void changePeriod(e.target.value);
              }}
            >
              {data.periods.map((p) => (
                <option key={p.value} value={p.value}>
                  {p.label}
                </option>
              ))}
            </select>
            <ChevronDown size={13} />
            <button
              type="button"
              className="icon-button"
              aria-label="Add reporting week"
              onClick={() => {
                setNewPeriod("");
                setPeriodError("");
                setPeriodOpen(true);
              }}
            >
              <Plus size={14} />
            </button>
          </div>
        </div>
      </div>
      <main id="main-content" className="main-content">
        <div className="stage-content" key={stage}>
          <Suspense
            fallback={
              <div className="page-loading">
                Putting your presentation together…
              </div>
            }
          >
            {stage === "overview" && <Overview />}
            {stage === "sources" && <Sources />}
            {stage === "presentation" && <PresentationPage />}
            {stage === "workstreams" && <Workstreams />}
            {stage === "review" && <Review />}
          </Suspense>
        </div>
      </main>
      <footer className="app-footer">
        <Brand small />
        <span>Weekly reporting workspace</span>
        <button
          onClick={() => {
            setHelpOpen(true);
            setAppearanceOpen(false);
          }}
        >
          About 5Flow
          <ExternalLink size={12} />
        </button>
      </footer>
      {periodOpen && (
        <Modal
          title="Add a reporting week"
          subtitle="Choose the week-ending date. Data is pulled only when you request it."
          onClose={closePeriod}
        >
          <form
            className="form-stack"
            onSubmit={async (event) => {
              event.preventDefault();
              try {
                await createPeriod(newPeriod);
                closePeriod();
              } catch (error) {
                setPeriodError((error as Error).message);
              }
            }}
          >
            <label>
              Week ending
              <input
                required
                type="date"
                value={newPeriod}
                onChange={(event) => setNewPeriod(event.target.value)}
              />
            </label>
            {periodError && (
              <p role="alert" className="form-error">
                {periodError}
              </p>
            )}
            <Button type="submit">
              Create week
              <Plus size={14} />
            </Button>
          </form>
        </Modal>
      )}
      {toast && (
        <div className="toast" role="status">
          <span>
            <Check size={15} />
          </span>
          {toast}
        </div>
      )}
      {helpOpen && (
        <Modal
          title="A clearer way to report."
          subtitle="Your weekly reporting workspace."
          onClose={closeHelp}
        >
          <div className="help-content">
            <p>
              Move through the five stages to bring your weekly report together.
              Monitor your APIs, edit workstreams, add your perspective and
              download an editable PowerPoint.
            </p>
            <div className="help-feature">
              <Badge tone="blue">Sample data</Badge>
              <p>
                Sample figures are labelled. Workstreams, notes and
                presentations are saved in PostgreSQL. Data pulls run only when
                you click Pull data.
              </p>
            </div>
            <p>
              Company SSO and source adapters can be enabled when their
              configuration and integrations are ready.
            </p>
            <Button onClick={closeHelp}>
              Got it
              <Check size={15} />
            </Button>
          </div>
        </Modal>
      )}
      {(notifications || profileOpen || appearanceOpen) && (
        <button
          tabIndex={-1}
          className="popover-dismiss"
          aria-label="Close menu"
          onClick={() => {
            setNotifications(false);
            setProfileOpen(false);
            setAppearanceOpen(false);
          }}
        />
      )}
    </div>
  );
}
