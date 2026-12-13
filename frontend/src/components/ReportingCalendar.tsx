import { useEffect, useId, useLayoutEffect, useRef, useState } from "react";
import type { KeyboardEvent } from "react";
import { CalendarDays, ChevronDown, ChevronLeft, ChevronRight } from "lucide-react";
import type { ReportingPeriod } from "../types";

const weekdays = ["Sat", "Sun", "Mon", "Tue", "Wed", "Thu", "Fri"];
const monthLabel = new Intl.DateTimeFormat(undefined, { month: "long", year: "numeric", timeZone: "UTC" });
const dayLabel = new Intl.DateTimeFormat(undefined, { dateStyle: "full", timeZone: "UTC" });
const weekLabel = new Intl.DateTimeFormat(undefined, { month: "short", day: "numeric", year: "numeric", timeZone: "UTC" });

function parseDay(iso: string) {
  return new Date(iso + "T00:00:00Z");
}

function dayKey(day: Date) {
  return day.toISOString().slice(0, 10);
}

function shiftDay(day: Date, amount: number) {
  const next = new Date(day);
  next.setUTCDate(next.getUTCDate() + amount);
  return next;
}

function startOfMonth(day: Date, shift = 0) {
  const next = new Date(day);
  next.setUTCDate(1);
  next.setUTCMonth(next.getUTCMonth() + shift);
  return next;
}

function weekStart(ending: string) {
  return dayKey(shiftDay(parseDay(ending), -6));
}

interface ReportingCalendarProps {
  period: string;
  periods: ReportingPeriod[];
  onChange: (period: string) => Promise<void>;
  onCreate: (period: string) => Promise<void>;
}

export default function ReportingCalendar({ period, periods, onChange, onCreate }: ReportingCalendarProps) {
  const [open, setOpen] = useState(false);
  const [month, setMonth] = useState(() => startOfMonth(parseDay(period)));
  const [focusedDay, setFocusedDay] = useState(period);
  const [choice, setChoice] = useState<{ day: string; week: string; from: string } | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const wrapper = useRef<HTMLDivElement>(null);
  const trigger = useRef<HTMLButtonElement>(null);
  const dayToFocus = useRef<string | null>(null);
  const id = useId();

  const selection = choice && (choice.from === period || choice.week === period) ? choice : null;
  const highlightedWeek = selection?.week ?? period;
  const selectedDay = selection?.day ?? period;
  const highlightedStart = weekStart(highlightedWeek);
  const saved = periods.find((week) => week.value === highlightedWeek);
  const current = periods.find((week) => week.value === period);

  useEffect(() => {
    if (!open) return;
    const dismiss = (event: PointerEvent) => {
      if (!wrapper.current?.contains(event.target as Node)) setOpen(false);
    };
    document.addEventListener("pointerdown", dismiss);
    return () => document.removeEventListener("pointerdown", dismiss);
  }, [open]);

  useLayoutEffect(() => {
    if (open && dayToFocus.current) {
      wrapper.current?.querySelector<HTMLButtonElement>(`[data-day="${dayToFocus.current}"]`)?.focus();
      dayToFocus.current = null;
    }
  });

  function showMonth(day: Date, focus = false) {
    const key = dayKey(day);
    if (focus) dayToFocus.current = key;
    setMonth(startOfMonth(day));
    setFocusedDay(key);
  }

  function moveDay(event: KeyboardEvent<HTMLButtonElement>, day: Date) {
    const column = (day.getUTCDay() + 1) % 7;
    const steps: Record<string, number> = {
      ArrowLeft: -1, ArrowRight: 1, ArrowUp: -7, ArrowDown: 7, Home: -column, End: 6 - column,
    };
    const distance = steps[event.key];
    if (distance === undefined) return;
    event.preventDefault();
    const next = shiftDay(day, distance);
    if (next.getUTCMonth() !== month.getUTCMonth() || next.getUTCFullYear() !== month.getUTCFullYear()) {
      showMonth(next, true);
    } else {
      dayToFocus.current = dayKey(next);
      setFocusedDay(dayKey(next));
    }
  }

  async function pick(day: Date) {
    const key = dayKey(day);
    const friday = dayKey(shiftDay(day, (5 - day.getUTCDay() + 7) % 7));
    const matchingWeek = [period, ...periods.map((week) => week.value)]
      .find((ending) => weekStart(ending) <= key && key <= ending);
    const week = periods.some((item) => item.value === friday) ? friday : matchingWeek ?? friday;
    setChoice({ day: key, week, from: period });
    setError("");
    if (week === period || !periods.some((item) => item.value === week)) return;
    setBusy(true);
    try {
      await onChange(week);
    } finally {
      setBusy(false);
    }
  }

  async function addWeek() {
    setBusy(true);
    setError("");
    try {
      await onCreate(highlightedWeek);
    } catch (failure) {
      setError(failure instanceof Error ? failure.message : "The week could not be added.");
    } finally {
      setBusy(false);
    }
  }

  const firstCell = shiftDay(month, -((month.getUTCDay() + 1) % 7));
  const rows = Array.from({ length: 6 }, (_, row) =>
    Array.from({ length: 7 }, (_, column) => shiftDay(firstCell, row * 7 + column)),
  );

  return (
    <div className="overview-calendar" ref={wrapper} onKeyDown={(event) => {
      if (event.key === "Escape" && open) {
        event.stopPropagation();
        setOpen(false);
        trigger.current?.focus();
      }
    }} onBlur={(event) => {
      if (!event.currentTarget.contains(event.relatedTarget)) setOpen(false);
    }}>
      <span className="overview-calendar-label" id={`${id}-label`}>Calendar</span>
      <button
        ref={trigger}
        type="button"
        className="overview-calendar-trigger"
        aria-labelledby={`${id}-label ${id}-current`}
        aria-expanded={open}
        aria-controls={open ? id : undefined}
        aria-haspopup="dialog"
        onClick={() => {
          if (!open) {
            showMonth(parseDay(selectedDay), true);
            setError("");
          }
          setOpen(!open);
        }}
      >
        <CalendarDays size={16} aria-hidden="true" />
        <span id={`${id}-current`}>{current?.label ?? weekLabel.format(parseDay(period))}</span>
        <ChevronDown size={15} aria-hidden="true" />
      </button>
      {open && (
        <div className="overview-calendar-popover" role="dialog" aria-labelledby={`${id}-month`} id={id}>
          <div className="overview-calendar-header">
            <button type="button" className="calendar-nav" aria-label="Previous month" onClick={() => showMonth(startOfMonth(month, -1))}>
              <ChevronLeft size={17} aria-hidden="true" />
            </button>
            <h2 id={`${id}-month`} aria-live="polite">{monthLabel.format(month)}</h2>
            <button type="button" className="calendar-nav" aria-label="Next month" onClick={() => showMonth(startOfMonth(month, 1))}>
              <ChevronRight size={17} aria-hidden="true" />
            </button>
          </div>
          <table className="overview-calendar-days" aria-labelledby={`${id}-month`}>
            <thead>
              <tr>{weekdays.map((day) => <th key={day} scope="col">{day}</th>)}</tr>
            </thead>
            <tbody>
              {rows.map((row) => (
                <tr key={dayKey(row[0])}>
                  {row.map((day) => {
                    const key = dayKey(day);
                    const inWeek = highlightedStart <= key && key <= highlightedWeek;
                    return (
                      <td key={key} data-in-week={inWeek} data-week-start={key === highlightedStart} data-week-end={key === highlightedWeek}>
                        <button
                          type="button"
                          data-day={key}
                          data-outside={day.getUTCMonth() !== month.getUTCMonth()}
                          aria-label={dayLabel.format(day)}
                          aria-pressed={inWeek}
                          aria-disabled={busy}
                          tabIndex={key === focusedDay ? 0 : -1}
                          onFocus={() => setFocusedDay(key)}
                          onKeyDown={(event) => moveDay(event, day)}
                          onClick={() => { if (!busy) void pick(day); }}
                        >
                          <span data-selected={key === selectedDay}>{day.getUTCDate()}</span>
                        </button>
                      </td>
                    );
                  })}
                </tr>
              ))}
            </tbody>
          </table>
          <div className="overview-calendar-footer">
            <span role="status">
              {busy ? "Loading reporting week…" : saved?.label ?? `No report for the week ending ${weekLabel.format(parseDay(highlightedWeek))}.`}
            </span>
            {!saved && !busy && (
              <button type="button" className="text-button" onClick={() => void addWeek()}>
                Add reporting week
              </button>
            )}
            {error && <span role="alert">{error}</span>}
          </div>
        </div>
      )}
    </div>
  );
}
