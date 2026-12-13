import { useEffect, useState } from "react";

export type ThemePreference = "light" | "dark" | "system";
const storageKey = "5flow-appearance";

function readPreference(): ThemePreference {
  try {
    const saved = localStorage.getItem(storageKey);
    if (saved === "light" || saved === "dark" || saved === "system")
      return saved;
  } catch {
    /* Use the system preference when browser storage is unavailable. */
  }
  return "system";
}

export function useTheme() {
  const [preference, setPreference] = useState<ThemePreference>(readPreference);
  const [systemDark, setSystemDark] = useState(
    () => window.matchMedia("(prefers-color-scheme: dark)").matches,
  );
  const resolved =
    preference === "system" ? (systemDark ? "dark" : "light") : preference;

  useEffect(() => {
    const media = window.matchMedia("(prefers-color-scheme: dark)");
    const update = () => setSystemDark(media.matches);
    media.addEventListener("change", update);
    return () => media.removeEventListener("change", update);
  }, []);

  useEffect(() => {
    document.documentElement.dataset.theme = resolved;
    document.documentElement.style.colorScheme = resolved;
    document
      .querySelector('meta[name="theme-color"]')
      ?.setAttribute("content", resolved === "dark" ? "#131517" : "#f7f8fa");
    try {
      localStorage.setItem(storageKey, preference);
    } catch {
      /* The selection still applies for this visit. */
    }
  }, [preference, resolved]);

  return { preference, setPreference, resolved };
}
