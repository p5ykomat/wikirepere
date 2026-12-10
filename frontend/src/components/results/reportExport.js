const asCell = value => {
  const text = value == null ? '' : String(value);
  const formula = typeof value === 'string' && /^[\s]*[=+@-]/.test(text);
  return '"' + (formula ? "'" + text : text).replaceAll('"', '""') + '"';
};

export function csvReport(report) {
  const { start, end } = report.period;
  const header = ['Article', 'Wiki', 'Page ID', 'Révision', 'Début UTC', 'Fin UTC',
    'Relevé UTC', 'Type', 'Date UTC', 'Indicateur', 'Valeur', 'État', 'Dénominateur', 'Source ou corpus', 'Section', 'Preuve', 'Modèle', 'Licence', 'Deuxième preuve'];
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
    const attention = article.attention;
    if (attention) {
      rows.push([...prefix, 'carte d’attention', null, 'article_revision', article.article_revision,
        attention.status, null, attention.article_url]);
      for (const section of attention.sections || []) {
        const label = section.title;
        for (const [key, findings, status] of [
          ['sources_discutees', section.discussed, attention.discussion_status],
          ['regles_de_blocage', section.blocked, !attention.block_lists.some(list => list.source) ? 'unavailable'
            : attention.block_lists.every(list => list.status === 'ok') ? 'ok' : 'partial'],
          ['cite_unseen', section.cite_unseen || [], attention.cite_unseen_status === 'ok' ? 'ok' : 'unavailable'],
        ]) {
          const value = ['ok', 'partial'].includes(status) ? new Set(findings.map(item => item.note)).size : null;
          rows.push([...prefix, 'carte d’attention', null, key, value, status, section.notes_with_urls, null, label]);
          for (const item of findings) {
            rows.push([...prefix, 'preuve', null, key, item.domain, 'observed', null,
              item.source, label, attention.article_url + '#' + encodeURIComponent(item.note)]);
          }
        }
        rows.push([...prefix, 'carte d’attention', null, 'references_demandees',
          attention.requests_status === 'ok' ? section.requests.length : null, attention.requests_status, null,
          attention.article_url, label]);
        for (const request of section.requests) {
          rows.push([...prefix, 'preuve', null, 'reference_demandee', request, 'observed', null,
            attention.article_url, label]);
        }
        rows.push([...prefix, 'carte d’attention', null, 'ajouts_annules_reperes',
          section.reverted_additions, attention.diffs.status, null, attention.article_url, label]);
      }
      if (attention.diffs) {
        rows.push([...prefix, 'couverture', null, 'diffs_annules_lus',
          attention.diffs.items.filter(item => item.kind === 'reverted').length,
          attention.diffs.status, attention.diffs.observed_reverted]);
        for (const item of attention.diffs.items) {
          const label = attention.sections.find(section => section.anchor === item.section)?.title;
          rows.push([...prefix, 'diff', item.date, item.kind, item.extract, 'observed', null, null, label, item.diff]);
          for (const url of item.urls) {
            rows.push([...prefix, 'lien ajouté', item.date, item.kind, url, 'observed', null, null, label, item.diff]);
          }
          for (const finding of [...item.discussed, ...item.blocked]) {
            rows.push([...prefix, 'preuve', item.date, finding.list || 'source_discutee', finding.domain,
              'observed', null, finding.source, label, item.diff]);
          }
        }
      }
      for (const mention of attention.current_mentions || []) {
        rows.push([...prefix, 'liens actuellement cités', null, 'articles_retrouves',
          mention.status === 'unavailable' ? null : mention.pages.length, mention.status, null, mention.url]);
        for (const page of mention.pages) {
          rows.push([...prefix, 'liens actuellement cités', null, 'article', page.title,
            mention.status, null, mention.url, null, page.url]);
        }
      }
      const rhythm = attention.rhythm;
      if (rhythm) {
        const { contributors, rule } = rhythm;
        rows.push([...prefix, 'rythme éditorial', null, 'reprises_observees',
          rhythm.resumptions_status === 'not_applicable' ? null : rhythm.resumptions.length,
          rhythm.resumptions_status, rhythm.returns_after_quiet, rule.quiet_days + ' jours / ' + rule.edits + ' modifications']);
        for (const event of rhythm.resumptions) {
          rows.push([...prefix, 'rythme éditorial', event.day, 'modifications_après_inactivite',
            event.edits, 'observed', event.quiet_days]);
        }
        rows.push([...prefix, 'rythme éditorial', null, 'modifications_comptes_plus_actifs',
          contributors.leading_edits, contributors.status, contributors.registered_edits]);
        rows.push([...prefix, 'rythme éditorial', null, 'comptes_plus_actifs',
          contributors.leading_accounts, contributors.status, contributors.accounts]);
      }
      const discussion = attention.discussion;
      if (discussion) {
        rows.push([...prefix, 'discussion', null, 'modifications', discussion.edits, discussion.status,
          discussion.with_section, discussion.url]);
        for (const thread of discussion.threads) {
          rows.push([...prefix, 'discussion', null, 'modifications_par_fil', thread.edits,
            discussion.status, discussion.with_section, discussion.url, thread.title, thread.diff]);
        }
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
  for (const group of report.repeated_links || []) {
    for (const page of group.articles) {
      for (const item of page.diffs) {
        rows.push([page.title, page.wiki, null, null, start, end, null, 'lien récurrent', item.date,
          group.kind, group.url, 'observed', group.articles.length, null, null, item.diff]);
      }
    }
  }
  const enrichment = report.enrichments;
  if (enrichment) {
    for (const [type, pairs, model, license, source] of [
      ['passage identique', enrichment.exact, null, null, null],
      ['rapprochement', enrichment.claims.items, enrichment.claims.model, enrichment.claims.license, enrichment.claims.source],
    ]) {
      for (const pair of pairs || []) {
        rows.push([pair.left.title, 'fr', pair.left.page_id, pair.left.revision, start, end, null, type, pair.left.date,
          pair.right.title, pair.score, pair.relation || (type === 'passage identique' ? 'observed' : 'unavailable'),
          null, source, null, pair.left.url, model, license, pair.right.url]);
      }
    }
    for (const article of enrichment.articles) {
      const current = report.pages.find(page => page.page_id === article.page_id && page.language === article.language);
      if (!current) continue;
      const prefix = [current.title, current.language, current.page_id, current.article_revision,
        start, end, current.collected_at];
      const enterprise = article.enterprise;
      if (enterprise) {
        rows.push([...prefix, 'Enterprise', null, 'references', enterprise.references, enterprise.status,
          null, enterprise.source, null, current.article_url]);
        for (const [key, value] of Object.entries(enterprise.signals || {})) {
          rows.push([...prefix, 'Enterprise', null, key, value, enterprise.status, null,
            enterprise.source, null, current.article_url, 'Lift Wing']);
        }
      }
      const discussion = article.discussion;
      if (discussion) {
        for (const item of discussion.items || []) {
          for (const proof of item.evidence) {
            rows.push([...prefix, 'synthèse', null, 'discussion', item.text, discussion.status, discussion.diffs_read,
              discussion.source, proof.title, proof.url, discussion.model, discussion.license]);
          }
        }
        if (!discussion.items?.length) {
          rows.push([...prefix, 'synthèse', null, 'discussion', null, discussion.status, discussion.diffs_read,
            discussion.source, null, null, discussion.model, discussion.license]);
        }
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
