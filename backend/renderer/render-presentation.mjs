import PptxGenJS from 'pptxgenjs';
import { readFile, writeFile } from 'node:fs/promises';

const input = JSON.parse(await readFile(process.argv[2], 'utf8'));
// PptxGenJS omits numeric zero in flat chart worksheets. A string zero is serialized as a numeric cell.
const chartValues = (values) => values.map(value => value === 0 ? '0' : value);
const pptx = new PptxGenJS();
pptx.layout = 'LAYOUT_WIDE';
pptx.author = input.author || '5Flow';
pptx.title = input.title || 'Weekly Status Report';
pptx.subject = '5Flow Weekly Status Report - MediaBox & DragonFly';
pptx.company = '5Flow Transformation Program';
pptx.theme = { headFontFace: 'Aptos Display', bodyFontFace: 'Aptos' };

for (const [position, index] of input.selection.entries()) {
  const item = input.workspace.slides[index];
  if (!item) continue;
  const slide = pptx.addSlide();

  // Attach native PowerPoint speaker notes if present
  if (item.speaker_notes) {
    slide.addNotes(String(item.speaker_notes));
  }
  const cover = item.kind === 'cover';

  // Base background and text colors
  slide.background = { color: cover ? '0F172A' : 'F8FAFC' };
  const primaryInk = cover ? 'FFFFFF' : '0F172A';
  const mutedInk = cover ? '94A3B8' : '64748B';

  // Header Brand & Titles
  slide.addText('5flow.', { x: 0.7, y: 0.35, w: 2.5, h: 0.35, fontSize: 18, bold: true, color: cover ? '38BDF8' : '2563EB' });
  slide.addText(item.title, { x: 0.7, y: cover ? 2.1 : 0.85, w: 11.9, h: cover ? 1.2 : 0.65, fontSize: cover ? 44 : 26, bold: true, color: primaryInk });
  slide.addText(item.subtitle, { x: 0.7, y: cover ? 3.4 : 1.55, w: 11.9, h: 0.35, fontSize: 13, color: mutedInk });

  // 1. Cover Slide
  if (cover) {
    item.paragraphs?.forEach((text, i) => {
      slide.addText(text, { x: 0.7, y: 4.5 + i * 0.6, w: 11.8, h: 0.45, fontSize: i === 0 ? 18 : 14, color: i === 0 ? '38BDF8' : '94A3B8', bold: i === 0 });
    });
  }

  // 6. Generic Table Slides (Delivery Plan, Health, Azure DevOps activity)
  else if (item.rows && item.headers) {
    const header = item.headers.map(text => ({ text, options: { bold: true, color: '0F172A', fill: { color: 'F1F5F9' } } }));
    const rows = item.rows.map((row, rowIndex) => row.map((text, columnIndex) => {
      const val = String(text);
      let fill = undefined;
      let color = '1E293B';
      if (val === 'P0') { fill = { color: 'FEE2E2' }; color = '991B1B'; }
      else if (val === 'P1') { fill = { color: 'FEF3C7' }; color = '92400E'; }
      else if (val === 'P2') { fill = { color: 'DBEAFE' }; color = '1E40AF'; }
      else if (val === 'Complete' || val === 'Completed') { fill = { color: 'DCFCE7' }; color = '166534'; }
      else if (val === 'InProgress') { fill = { color: 'E0E7FF' }; color = '3730A3'; }
      const link = columnIndex === 0 && item.row_links?.[rowIndex];
      return { text: val, options: { fill, color, ...(link ? { hyperlink: { url: link } } : {}) } };
    }));
    slide.addTable([header, ...rows], {
      x: 0.7, y: 2.1, w: 11.9,
      border: { type: 'solid', pt: 0.5, color: 'CBD5E1' },
      color: '1E293B', fontFace: 'Aptos', fontSize: rows.length > 8 ? 8.5 : 10,
      rowH: rows.length > 8 ? 0.3 : 0.42, margin: 0.08, autoPage: false, valign: 'middle',
      ...(item.headers[0] === 'Azure item' ? { colW: [6.1, 1.2, 1.5, 3.1] } : {})
    });
  }

  else if (item.kind === 'chart' && item.chart?.labels.length) {
    slide.addChart(pptx.ChartType.bar, item.chart.series.map(series => ({
      ...series, values: chartValues(series.values), labels: item.chart.labels,
    })), {
      x: 0.75, y: 2.05, w: 11.8, h: 4.75,
      barDir: 'bar', barGrouping: 'stacked',
      chartColors: ['2563EB', 'CBD5E1'],
      showLegend: item.chart.series.length > 1, legendPos: 'b',
      catAxisLabelFontSize: 11, valAxisLabelFontSize: 10,
    });
  }

  // 7. Flow Chart (Opened vs Closed Line Chart)
  else if (item.kind === 'flow' && item.series?.length) {
    slide.addChart(pptx.ChartType.line, ['opened', 'closed'].map(key => ({
      name: key === 'opened' ? 'Opened' : 'Closed',
      labels: item.series.map(row => row.week),
      values: chartValues(item.series.map(row => row[key]))
    })), {
      x: 0.7, y: 2.2, w: 11.8, h: 4.5,
      showLegend: true, legendPos: 'b',
      chartColors: ['94A3B8', '2563EB'],
      valAxisTitle: 'Tickets / week', showValue: false,
      catAxisLabelFontSize: 11, valAxisLabelFontSize: 10
    });
  }

  // 8. Standard Metric Cards
  else if (item.metrics) {
    const columns = item.metrics.length > 4 ? 4 : 2;
    const width = 11.7 / columns;
    item.metrics.forEach((metric, i) => {
      const x = 0.7 + (i % columns) * width;
      const y = 2.4 + Math.floor(i / columns) * 1.8;
      slide.addShape(pptx.ShapeType.roundRect, { x, y, w: width - 0.2, h: 1.6, fill: { color: 'FFFFFF' }, line: { color: 'E2E8F0', width: 1 }, rectRadius: 0.1 });
      slide.addText(metric.label, { x: x + 0.15, y: y + 0.15, w: width - 0.5, h: 0.3, fontSize: 11, color: '64748B' });
      slide.addText(metric.value, { x: x + 0.15, y: y + 0.45, w: width - 0.5, h: 0.65, fontSize: 32, bold: true, color: '0F172A' });
      slide.addText(metric.detail, { x: x + 0.15, y: y + 1.15, w: width - 0.5, h: 0.35, fontSize: 9.5, color: '64748B' });
    });
  }

  // 9. Standard Text Slide
  else if (item.paragraphs) {
    item.paragraphs.forEach((text, i) => {
      slide.addShape(pptx.ShapeType.roundRect, { x: 0.7, y: 2.1 + i * 2.2, w: 11.9, h: 2.0, fill: { color: 'FFFFFF' }, line: { color: 'E2E8F0', width: 1 }, rectRadius: 0.1 });
      slide.addText(text, { x: 0.9, y: 2.3 + i * 2.2, w: 11.5, h: 1.6, fontSize: 13, color: '334155', valign: 'top', fit: 'shrink' });
    });
  }

  // Footer Tagline
  const kind = item.dataKind || input.workspace.dataKind;
  const label = kind === 'sample' ? 'SAMPLE DATA' : kind === 'empty' ? 'AWAITING DATA' : 'SAVED SOURCE DATA';
  slide.addText(`${label} · 5FLOW WSR · ${input.workspace.period} · Slide ${String(position + 1).padStart(2, '0')}`, {
    x: 0.7, y: 7.1, w: 11.8, h: 0.2, fontSize: 9, color: cover ? '64748B' : '94A3B8'
  });
}

await writeFile(process.argv[3], await pptx.write({ outputType: 'nodebuffer' }));
