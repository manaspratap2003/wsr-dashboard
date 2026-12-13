import { useId } from "react";
import { displayMetric } from "../data/workspace";
import type { ProjectReport, RegressionMatrixRow } from "../types";

interface MatrixProps {
  title: string;
  description: string;
  headers: string[];
  rows: string[][];
}

function Matrix({ title, description, headers, rows }: MatrixProps) {
  const titleId = useId();
  return (
    <section className="panel reporting-matrix" aria-labelledby={titleId}>
      <div className="panel-heading">
        <div>
          <h2 id={titleId}>{title}</h2>
          <p>{description}</p>
        </div>
      </div>
      {rows.length > 0 ? (
        <div className="reporting-matrix-scroll" role="region" aria-labelledby={titleId} tabIndex={0}>
          <table aria-labelledby={titleId}>
            <thead>
              <tr>
                <th scope="col">Application</th>
                {headers.map((header) => <th key={header} scope="col">{header}</th>)}
              </tr>
            </thead>
            <tbody>
              {rows.map(([application, ...values]) => (
                <tr key={application}>
                  <th scope="row">{application}</th>
                  {values.map((value, index) => <td key={headers[index]}>{value}</td>)}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      ) : <p className="small-muted">No source data for this reporting week.</p>}
    </section>
  );
}

const sourceLabels = { live: "Saved data", sample: "Sample data", empty: "Awaiting data" };

export function CustomerTickets({ projects }: { projects: ProjectReport[] }) {
  return <Matrix
    title="Customer ticket matrix"
    description="SC and client ticket counts use their own reporting cohorts. A dash indicates unavailable data."
    headers={["Source", "SC window", "SC total", "SC closed", "SC open", "SC awaiting info", "SC awaiting change", "Client new", "Client closed", "Client open", "SLA breaches"]}
    rows={projects.map(({ name, customerTickets: tickets, dataKind }) => [
      name, sourceLabels[dataKind], tickets?.scWindow ?? "—",
      displayMetric(tickets?.scTotal), displayMetric(tickets?.scClosed), displayMetric(tickets?.scOpen),
      displayMetric(tickets?.scAwaitingInfo), displayMetric(tickets?.scAwaitingChange),
      displayMetric(tickets?.customerRaised), displayMetric(tickets?.customerClosed),
      displayMetric(tickets?.customerOpen), displayMetric(tickets?.slaBreaches),
    ])}
  />;
}

export function DeliveryScorecard({ projects }: { projects: ProjectReport[] }) {
  return <Matrix
    title="Delivery scorecard"
    description="Reporting-week activity, backlog at cutoff, and the median cycle time for the previous 30 days."
    headers={["Source", "Opened", "Completed", "Updated", "Backlog", "Cycle time", "Avg. velocity"]}
    rows={projects.map(({ name, deliveryScorecard: delivery, dataKind }) => [
      name, sourceLabels[dataKind], displayMetric(delivery?.opened), displayMetric(delivery?.completed),
      displayMetric(delivery?.updated), displayMetric(delivery?.backlog),
      displayMetric(delivery?.cycleDays, "d"), displayMetric(delivery?.velocity, " SP"),
    ])}
  />;
}

export function RegressionMatrix({ rows }: { rows: RegressionMatrixRow[] }) {
  return <Matrix
    title="Regression matrix"
    description="Continuous Testing (CT) is the share of recorded regressions caught before escape. A dash indicates unavailable data."
    headers={["Source", "Cases", "Automated cases", "Coverage", "Caught", "Escaped", "CT", "Flaky runs", "Execution"]}
    rows={rows.map((row) => [
      row.application, sourceLabels[row.dataKind], displayMetric(row.cases), displayMetric(row.automatedCases),
      displayMetric(row.automatedCoverage, "%"), displayMetric(row.caught), displayMetric(row.escaped),
      displayMetric(row.ct, "%"), displayMetric(row.flaky, "%"), row.execution ?? "—",
    ])}
  />;
}
