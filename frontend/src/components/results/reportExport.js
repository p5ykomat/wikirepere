const asCell = value => {
  const text = value == null ? '' : String(value);
  const formula = typeof value === 'string' && /^[\s]*[=+@-]/.test(text);
  return '"' + (formula ? "'" + text : text).replaceAll('"', '""') + '"';
};

export function csvReport(report) {
  const { start, end } = report.period;
  const header = ['Article', 'Wiki', 'Page ID', 'Révision', 'Début UTC', 'Fin UTC',
    'Relevé UTC', 'Type', 'Date UTC', 'Indicateur', 'Valeur', 'État', 'Dénominateur', 'Source ou corpus'];
  const rows = [header];
  for (const article of report.pages) {
    const prefix = [article.title, article.language, article.page_id, article.article_revision,
      start, end, article.collected_at];
    if (article.last_edit_at) {
      rows.push([...prefix, 'article', null, 'last_edit_at', article.last_edit_at, 'ok', null, null]);
    }
    for (const badge of article.article_badges?.badges || []) {
      rows.push([...prefix, 'article', null, 'community_badge', badge, 'ok', null, article.article_badges.wikidata_item]);
    }
    for (const [key, result] of Object.entries(article.stats)) {
      rows.push([...prefix, 'statistique', null, key, result.value, result.status, result.denominator, null]);
    }
    const cite = article.cite_unseen;
    rows.push([...prefix, 'statistique', null, 'cite_unseen_share', cite.share, cite.status,
      cite.references_with_url, cite.source_revision]);
    for (const group of article.comparison.groups) {
      for (const [key, result] of Object.entries(group.metrics)) {
        rows.push([...prefix, 'comparaison', null, key + '_percentile', result.percentile,
          result.status, result.observations, [group.key, article.comparison.dataset_id, result.scope].filter(Boolean).join(' / ')]);
      }
    }
    for (const { day, ...series } of article.timeline) {
      for (const [key, value] of Object.entries(series)) {
        const status = key === 'views' ? article.stats.views.status :
          key === 'edits' ? article.stats.edits.status : article.stats.reverted_edit_share.status;
        rows.push([...prefix, 'chronologie', day, key, value, value == null ? 'unavailable' : status, null, null]);
      }
    }
    for (const note of cite.references || []) {
      for (const url of note.urls) {
        rows.push([...prefix, 'référence', null, note.id, url, cite.status, null, cite.source_revision]);
      }
    }
    for (const item of article.topics.items) {
      rows.push([...prefix, 'thématique', null, item.topic, item.score, article.topics.status, null, article.topics.model]);
    }
    for (const event of article.protection.events) {
      rows.push([...prefix, 'protection', event.date, event.action, event.id, article.protection.events_status, null, null]);
    }
    if (article.blocks.history) {
      const history = article.blocks.history;
      rows.push([...prefix, 'blocage historique', history.cutoff, 'editors_with_public_block',
        history.editors_with_public_block, history.status, history.covered_editors, null]);
    }
    for (const [key, value] of Object.entries(article.blocks)) {
      if (typeof value === 'number' && key !== 'http_status') {
        rows.push([...prefix, 'blocage', null, key, value, article.blocks.status, article.blocks.registered_editors, null]);
      }
    }
  }
  for (const failure of report.unavailable_pages) {
    rows.push([failure.title, null, null, null, start, end, null, 'article', null, null, null, failure.status]);
  }
  return '\uFEFF' + rows.map(row => header.map((_, index) => asCell(row[index])).join(';')).join('\r\n');
}

export function downloadReport(report, format) {
  const contents = format === 'csv' ? csvReport(report) : JSON.stringify(report, null, 2);
  const blob = new Blob([contents], { type: format === 'csv' ? 'text/csv;charset=utf-8' : 'application/json' });
  const href = URL.createObjectURL(blob);
  const link = document.createElement('a');
  link.href = href;
  link.download = `wikirepere-${report.period.start}-${report.period.end}.${format}`;
  document.body.append(link);
  link.click();
  link.remove();
  setTimeout(() => URL.revokeObjectURL(href), 1000);
}
