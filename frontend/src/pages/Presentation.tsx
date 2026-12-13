import { useState } from "react";
import {
  ChevronLeft,
  ChevronRight,
  Download,
  LoaderCircle,
  Monitor,
  Search,
} from "lucide-react";
import { Badge, Button, CheckMark, PageHeading } from "../components/ui";
import { useWorkspace } from "../lib/store";

export default function Presentation() {
  const { data, exportReport, notify } = useWorkspace();
  const slides = data.slides;
  const [current, setCurrent] = useState(0);
  const [search, setSearch] = useState("");
  const [showAppendix, setShowAppendix] = useState(false);
  const [excluded, setExcluded] = useState<string[]>([]);
  const selection = slides.flatMap((item, i) => excluded.includes(item.id) ? [] : [i]);
  const entries = slides.map((item, index) => ({ item, index }));
  const matches = entries.filter(({ item }) =>
    `${item.title} ${item.section ?? ""}`.toLowerCase().includes(search.trim().toLowerCase()),
  );
  const isAppendix = (id: string) => /^(df|mb)_(estimates|workload|columns)_\d+$/.test(id);
  const mainSlides = matches.filter(({ item }) => !isAppendix(item.id));
  const appendix = matches.filter(({ item }) => isAppendix(item.id));
  const title = "5Flow Weekly Status Report - MediaBox & DragonFly";
  const [exporting, setExporting] = useState(false);
  const [wide, setWide] = useState(false);
  const activeIndex = Math.min(current, Math.max(slides.length - 1, 0));
  const slide = slides[activeIndex];
  const chart = slide?.chart;
  const chartMaximum = Math.max(
    1,
    ...(slide?.series || []).flatMap((point) => [point.opened, point.closed]),
  );
  const period = data.periods.find((p) => p.value === data.period) || { value: data.period, label: data.period, ending: data.period };

  const toggle = (i: number) => {
    const id = slides[i].id;
    setExcluded((previous) => previous.includes(id)
      ? previous.filter((value) => value !== id)
      : [...previous, id]);
  };

  const download = async () => {
    setExporting(true);
    try {
      await exportReport(selection, title, selection.map((index) => slides[index].id));
      notify("Your saved PowerPoint presentation is ready. Check your downloads.");
    } catch (error) {
      notify((error as Error).message);
    } finally {
      setExporting(false);
    }
  };

  if (!slide) return <PageHeading eyebrow="" title="Presentation" description="Loading the reporting slides." />;

  const renderSlideLink = ({ item, index }: (typeof entries)[number]) => {
    const included = !excluded.includes(item.id);
    return (
      <div key={item.id} className={`slide-list-item ${activeIndex === index ? "active" : ""}`}>
        <button type="button" className="slide-include" onClick={() => toggle(index)}
          aria-label={`${included ? "Exclude" : "Include"} slide ${index + 1}`} aria-pressed={included}>
          <CheckMark checked={included} />
        </button>
        <button type="button" className="slide-select" onClick={() => setCurrent(index)}
          aria-current={activeIndex === index ? "true" : undefined}>
          <span className="slide-index">{String(index + 1).padStart(2, "0")}</span>
          <span>{item.title}</span>
        </button>
      </div>
    );
  };

  return (
    <section className="wsr-presentation" aria-label="WSR Presentation">
      <PageHeading
        eyebrow={period.label}
        title="WSR Presentation"
        description="Review delivery, risks, and estimates for Dragonfly and Mediabox."
        action={
          <Button
            onClick={download}
            disabled={exporting || !selection.length || !title.trim()}
          >
            {exporting ? (
              <LoaderCircle size={16} className="spinning" />
            ) : (
              <Download size={16} />
            )}{" "}
            {exporting ? "Generating PowerPoint…" : "Download PowerPoint"}
          </Button>
        }
      />
      <div className={`presentation-layout ${wide ? "expanded" : ""}`}>
        <aside className="panel slide-list">
          <div className="slide-list-heading">
            <div>
              <h2>Your presentation</h2>
              <span>
                {selection.length} of {slides.length} slides included
              </span>
            </div>
            <button
              className="text-button"
              onClick={() =>
                setExcluded(selection.length === slides.length ? slides.map((item) => item.id) : [])
              }
            >
              {selection.length === slides.length ? "Clear" : "Select all"}
            </button>
          </div>
          <label className="slide-search">
            <Search size={16} aria-hidden="true" />
            <input type="search" value={search} onChange={(event) => setSearch(event.target.value)}
              placeholder="Find a slide" aria-label="Find a slide" />
          </label>
          <nav className="slide-items" aria-label="Slide outline">
            {mainSlides.map(renderSlideLink)}
            {appendix.length > 0 && (
              <>
                <button type="button" className="slide-appendix-toggle" aria-expanded={showAppendix || Boolean(search.trim())}
                  onClick={() => setShowAppendix((open) => !open)} disabled={Boolean(search.trim())}>
                  <ChevronRight size={16} />
                  Appendix <span>{appendix.length}</span>
                </button>
                {(showAppendix || search.trim()) && appendix.map(renderSlideLink)}
              </>
            )}
            {!matches.length && <p className="slide-empty">No slides match your search.</p>}
          </nav>
        </aside>
        <div className="presentation-main">
          <div className="preview-toolbar">
            <div>
              <strong>{slide.section || "Weekly report"}</strong>
              <Badge>{activeIndex + 1} / {slides.length}</Badge>
            </div>
            <button className="text-button" onClick={() => setWide(!wide)}>
              <Monitor size={15} />
              {wide ? "Show slide list" : "Focus view"}
            </button>
          </div>
          <div className="preview-stage">
            <div
              className={`slide-preview ${slide.kind === "cover" ? "cover-slide" : ""}`}
            >
              <div className="slide-brand">
                5flow<span>.</span>
              </div>
              {slide.kind === "cover" ? (
                <>
                  <div className="slide-cover-eyebrow">
                    5FLOW TRANSFORMATION PROGRAM
                  </div>
                  <h2>{slide.title}</h2>
                  <p>{slide.subtitle}</p>
                  <div className="slide-cover-bottom">Azure DevOps · Dragonfly and Mediabox</div>
                </>
              ) : (
                <>
                  <h2>{slide.title}</h2>
                  <p className="slide-subtitle">{slide.subtitle}</p>
                  {slide.metrics && (
                    <div
                      className={`slide-metrics ${slide.metrics.length > 4 ? "eight" : ""}`}
                    >
                      {slide.metrics.map((m) => (
                        <div key={m.label}>
                          <span>{m.label}</span>
                          <strong>{m.value}</strong>
                          <small>{m.detail}</small>
                        </div>
                      ))}
                    </div>
                  )}
                  {slide.rows && (
                    <div className="slide-table-scroll">
                      <table className="slide-table">
                        <thead>
                          <tr>
                            {slide.headers?.map((h: string) => (
                              <th key={h}>{h}</th>
                            ))}
                          </tr>
                        </thead>
                        <tbody>
                          {slide.rows.map((row, i) => (
                            <tr key={i}>
                              {row.map((cell, j) => {
                                const val = String(cell);
                                const isP0 = val === "P0";
                                const isP1 = val === "P1";
                                const isP2 = val === "P2";
                                return (
                                  <td key={j}>
                                    {isP0 || isP1 || isP2 ? (
                                      <span className={`apple-tag tag-p${isP0 ? 0 : isP1 ? 1 : 2}`}>
                                        {val}
                                      </span>
                                    ) : j === 0 && slide.row_links?.[i] ? (
                                      <a href={slide.row_links[i] ?? undefined} target="_blank" rel="noreferrer">{cell}</a>
                                    ) : (
                                      cell
                                    )}
                                  </td>
                                );
                              })}
                            </tr>
                          ))}
                        </tbody>
                      </table>
                    </div>
                  )}
                  {chart && (
                    <div className="preview-data-chart">
                      {chart.labels.map((label, index) => {
                        const series = chart.series;
                        const maximum = Math.max(1, ...chart.labels.map((_, i) =>
                          series.reduce((total, entry) => total + entry.values[i], 0)));
                        return <div className="preview-data-row" key={index}>
                          <span>{label}</span>
                          <div className="preview-data-track">
                            {series.map((entry) => <div key={entry.name}
                              style={{ width: `${entry.values[index] / maximum * 100}%` }}
                              title={`${entry.name} · ${entry.values[index]}`} />)}
                          </div>
                          <strong>{series.map((entry) => entry.values[index]).join(" / ")}</strong>
                        </div>;
                      })}
                      <small>{chart.series.map((entry) => entry.name).join(" / ")}</small>
                    </div>
                  )}
                  {slide.kind === "flow" && (
                    <div className="slide-bars">
                      {(slide.series || []).map((w) => (
                        <div key={w.week}>
                          <div className="slide-bar-pair">
                            <i
                              style={{
                                height: `${(w.opened / chartMaximum) * 100}%`,
                              }}
                              title={`${w.opened} opened`}
                            />
                            <i
                              style={{
                                height: `${(w.closed / chartMaximum) * 100}%`,
                              }}
                              title={`${w.closed} closed`}
                            />
                          </div>
                          <span>{w.week}</span>
                        </div>
                      ))}
                      <span className="slide-chart-key">
                        Opened / Closed · tickets per week
                      </span>
                    </div>
                  )}
                  {slide.paragraphs && (
                    <div
                      className={
                        slide.kind === "text"
                          ? "slide-paragraphs"
                          : "slide-footnote"
                      }
                    >
                      {slide.paragraphs.map((p: string, i: number) => (
                        <p key={i}>{p}</p>
                      ))}
                    </div>
                  )}
                </>
              )}
              <div className="slide-page-footer">
                <span>
                  {(slide.dataKind || data.dataKind) === "sample"
                    ? "SAMPLE DATA"
                    : (slide.dataKind || data.dataKind) === "live"
                      ? "SAVED SOURCE DATA"
                      : "AWAITING DATA"}
                </span>
                <span>{String(activeIndex + 1).padStart(2, "0")}</span>
              </div>
            </div>
            {/* Native PowerPoint Speaker Notes Preview */}
            {slide.speaker_notes && (
              <div className="slide-speaker-notes-box">
                <div className="speaker-notes-header">
                  <strong>Speaker notes</strong>
                </div>
                <p className="speaker-notes-content">{slide.speaker_notes}</p>
              </div>
            )}
          </div>
          <div className="preview-pagination">
            <span>
              {activeIndex + 1} of {slides.length} slides{" "}
              <span className="small-muted">
                ·{" "}
                {selection.includes(activeIndex)
                  ? "Included in export"
                  : "Excluded from export"}
              </span>
            </span>
            <div className="pagination-arrows">
              <button
                className="ghost-button"
                onClick={() => setCurrent(Math.max(0, activeIndex - 1))}
                disabled={activeIndex === 0}
                aria-label="Previous slide"
              >
                <ChevronLeft size={16} />
              </button>
              <button
                className="ghost-button"
                onClick={() =>
                  setCurrent(Math.min(slides.length - 1, activeIndex + 1))
                }
                disabled={activeIndex === slides.length - 1}
                aria-label="Next slide"
              >
                <ChevronRight size={16} />
              </button>
            </div>
          </div>
        </div>
      </div>
    </section>
  );
}
