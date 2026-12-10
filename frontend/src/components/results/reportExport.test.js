import { csvReport } from './reportExport';

test('exports measured zeros, leaves missing values blank and protects spreadsheet formulas', () => {
  const csv = csvReport({
    period: { start: '2026-09-08', end: '2026-12-06' },
    unavailable_pages: [{ title: '=formule()', status: 'unavailable' }],
    pages: [{
      title: 'Article', language: 'fr', page_id: 1, stats: {
        views: { value: null, status: 'unavailable' },
        edits: { value: 0, status: 'ok' },
      },
      timeline: [{ day: '2026-12-06', views: null, edits: 0 }],
      cite_unseen: { status: 'source_unavailable' },
      comparison: { groups: [] }, topics: { items: [] }, protection: { events: [] }, blocks: {},
    }],
  });
  expect(csv).toContain('"views";"";"unavailable"');
  expect(csv).toContain('"edits";"0";"ok"');
  expect(csv).toContain('"\'=formule()"');
});
