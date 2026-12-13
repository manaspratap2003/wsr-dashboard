import { createPortal } from "react-dom";
import { useEffect, useId, useRef } from "react";
import type { ReactNode, ButtonHTMLAttributes, RefObject } from "react";
import { ArrowRight, Check, X } from "lucide-react";

const dialogStack: Array<HTMLElement> = [];
let previousOverflow = "";
let previousRootInert = false;

export function useDialogAccessibility(
  active: boolean,
  onClose: () => void,
  containerRef: RefObject<HTMLElement | null>,
) {
  const closeRef = useRef(onClose);
  useEffect(() => { closeRef.current = onClose; }, [onClose]);

  useEffect(() => {
    const container = containerRef.current;
    if (!active || !container) return;
    const previous = document.activeElement as HTMLElement | null;
    const appRoot = document.getElementById("root");
    if (!dialogStack.length) {
      previousOverflow = document.body.style.overflow;
      previousRootInert = appRoot?.inert ?? false;
      document.body.style.overflow = "hidden";
      if (appRoot) appRoot.inert = true;
    } else {
      dialogStack.at(-1)!.inert = true;
    }
    dialogStack.push(container);
    const getFocusable = () =>
      Array.from(
        container.querySelectorAll<HTMLElement>(
          'button:not(:disabled), input:not(:disabled), textarea:not(:disabled), select:not(:disabled), a[href], summary, [tabindex="0"]',
        ) || [],
      ).filter((element) => element.getClientRects().length > 0);
    const focusTimer = window.setTimeout(() => {
      (getFocusable()[0] ?? container).focus();
    }, 0);
    const handleKey = (event: KeyboardEvent) => {
      if (dialogStack.at(-1) !== container) return;
      if (event.key === "Escape") {
        event.stopPropagation();
        closeRef.current();
      }
      if (event.key === "Tab") {
        const items = getFocusable();
        if (!items.length) return;
        const first = items[0];
        const last = items[items.length - 1];
        if (event.shiftKey && document.activeElement === first) {
          event.preventDefault();
          last?.focus();
        } else if (!event.shiftKey && document.activeElement === last) {
          event.preventDefault();
          first?.focus();
        }
      }
    };
    document.addEventListener("keydown", handleKey);
    return () => {
      const wasTop = dialogStack.at(-1) === container;
      const index = dialogStack.lastIndexOf(container);
      if (index !== -1) dialogStack.splice(index, 1);
      window.clearTimeout(focusTimer);
      document.removeEventListener("keydown", handleKey);
      const top = dialogStack.at(-1);
      if (top) {
        top.inert = false;
      } else {
        document.body.style.overflow = previousOverflow;
        if (appRoot) appRoot.inert = previousRootInert;
      }
      if (wasTop) {
        if (previous?.isConnected && (!top || top.contains(previous))) previous.focus();
        else if (top) top.focus();
      }
    };
  }, [active, containerRef]);
}
export function Button({
  children,
  variant = "primary",
  className = "",
  ...props
}: ButtonHTMLAttributes<HTMLButtonElement> & {
  variant?: "primary" | "secondary" | "ghost";
}) {
  return (
    <button className={`button ${variant} ${className}`} {...props}>
      {children}
    </button>
  );
}
export function Badge({
  children,
  tone = "neutral",
}: {
  children: ReactNode;
  tone?: string;
}) {
  return (
    <span className={`badge ${tone}`}>
      <span className="status-dot" />
      {children}
    </span>
  );
}
export function Brand({ small = false }: { small?: boolean }) {
  return (
    <div className={`brand ${small ? "small" : ""}`}>
      <span className="brand-mark">
        <i />
        <i />
        <i />
      </span>
      <span>
        5flow<span className="brand-period">.</span>
      </span>
    </div>
  );
}
export function Avatar({
  name,
  className = "",
}: {
  name: string;
  className?: string;
}) {
  return (
    <span className={`avatar ${className}`}>
      {name
        .split(" ")
        .map((x) => x[0])
        .slice(0, 2)
        .join("")}
    </span>
  );
}
export function PageHeading({
  eyebrow,
  title,
  description,
  action,
}: {
  eyebrow: string;
  title: string;
  description: string;
  action?: ReactNode;
}) {
  return (
    <div className="page-heading">
      <div>
        <div className="eyebrow">{eyebrow}</div>
        <h1>{title}</h1>
        <p>{description}</p>
      </div>
      {action && <div className="heading-action">{action}</div>}
    </div>
  );
}
export function StageFooter({
  label,
  action,
  onNext,
}: {
  label: string;
  action: string;
  onNext: () => void;
}) {
  return (
    <div className="stage-footer">
      <div>
        <span className="footer-dot" />
        <span>{label}</span>
      </div>
      <Button onClick={onNext}>
        {action}
        <ArrowRight size={16} />
      </Button>
    </div>
  );
}
export function Modal({
  title,
  subtitle,
  children,
  onClose,
  wide = false,
}: {
  title: string;
  subtitle?: string;
  children: ReactNode;
  onClose: () => void;
  wide?: boolean;
}) {
  const ref = useRef<HTMLDivElement>(null);
  const titleId = useId();
  useDialogAccessibility(true, onClose, ref);
  return createPortal(
    <div
      className="modal-backdrop"
      onMouseDown={(e) => {
        if (e.target === e.currentTarget) onClose();
      }}
    >
      <div
        ref={ref}
        className={`modal ${wide ? "wide" : ""}`}
        role="dialog"
        aria-modal="true"
        aria-labelledby={titleId}
      >
        <button
          className="icon-button modal-close"
          onClick={onClose}
          aria-label="Close dialog"
        >
          <X size={20} />
        </button>
        <div className="modal-heading">
          <h2 id={titleId}>{title}</h2>
          {subtitle && <p>{subtitle}</p>}
        </div>
        {children}
      </div>
    </div>,
    document.body,
  );
}
export function CheckMark({ checked }: { checked: boolean }) {
  return (
    <span className={`check-mark ${checked ? "checked" : ""}`}>
      {checked && <Check size={13} />}
    </span>
  );
}
