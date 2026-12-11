import React, { useState } from 'react';
import { API_BASE } from '../../services/api';

const wholeNumber = new Intl.NumberFormat('fr');
const count = value => value == null ? 'Indisponible' : wholeNumber.format(value);
const official = {
  blocked: 'Signalé par le filtre anti-spam de Wikipédia',
  clear: 'Aucun blocage signalé par le filtre anti-spam',
  unavailable: 'Contrôle officiel indisponible',
};

function RuleMatches({ rules }) {
  return <ul>{rules.map(rule => <li key={rule.source + ':' + (rule.line ?? rule.rule_id)}>
    <a href={rule.source}>{rule.list}{rule.line != null && `, ligne ${rule.line}`}</a>{' '}
    <code className="wr-link-scan-text">{rule.rule}</code>
  </li>)}</ul>;
}

function LinkResults({ scan }) {
  const [all, setAll] = useState(false);
  const selected = all ? scan.rows : scan.rows.filter(row => row.official !== 'clear' || row.rules.length || row.exceptions.length || row.domains?.length || row.context?.length);
  return <>
    <p>{count(scan.blocked_links)} liens signalés par Wikipédia sur {count(scan.checked_links)} contrôlés. {count(scan.total_links)} liens externes distincts dans l’article.</p>
    {scan.total_links > scan.checked_links && <p>Couverture partielle du contrôle officiel. {count(scan.checked_links)} liens sur {count(scan.total_links)} ont reçu une réponse.</p>}
    {scan.rows.length > selected.length && <button type="button" onClick={() => setAll(true)}>Afficher tous les liens du contrôle</button>}
    {all && <button type="button" onClick={() => setAll(false)}>Afficher les liens à examiner</button>}
    {selected.length ? <ul className="wr-link-scan-results">{selected.map(row => <li key={row.url}>
      <strong className="wr-link-scan-text">{row.url}</strong>
      <p>{official[row.official]}</p>
      {row.official === 'blocked' && row.rules.length === 0 && <p>Règle non identifiée dans les listes consultées.</p>}
      {row.rules.length > 0 && <><p>Règles correspondantes</p><RuleMatches rules={row.rules} /></>}
      {row.domains?.length > 0 && <><p>Entrées des listes de domaines bloqués</p><RuleMatches rules={row.domains} /></>}
      {row.exceptions.length > 0 && <><p>Exceptions locales correspondantes</p><RuleMatches rules={row.exceptions} /></>}
      {row.context?.length > 0 && <div>
        <p>Repères éditoriaux</p>
        <ul>{row.context.map(entry => <li key={entry.list + entry.source + entry.name + (entry.domain || '')}>
          <a href={entry.source}>{entry.list} · {entry.name}</a>
          {entry.date && <> <time dateTime={entry.date}>{new Date(entry.date + 'T12:00:00Z').toLocaleDateString('fr-FR', { timeZone: 'UTC' })}</time></>}
        </li>)}</ul>
      </div>}
      <p>Dans l’article{' '}{row.positions.map((position, index) => <React.Fragment key={position.label + index}>
        {index > 0 && ' · '}{position.note
          ? <a href={scan.article_url + '#' + encodeURIComponent(position.anchor)}>Note {position.label}</a>
          : <a href={scan.article_url + (position.anchor ? '#' + encodeURIComponent(position.anchor) : '')}>{position.label}</a>}
      </React.Fragment>)}</p>
    </li>)}</ul> : <p>Aucun lien à examiner dans le résultat reçu.</p>}
  </>;
}

export function ScanResults({ scan, lists = [] }) {
  const enhanced = new Map((scan?.coverage || []).map(list => [list.label, list]));
  const rows = [...lists.map(list => enhanced.get(list.label) || list),
    ...Array.from(enhanced.values()).filter(list => !lists.some(current => current.label === list.label))];
  return <>
    {rows.length > 0 && <div className="wr-table-wrap" role="region" aria-label="Comptage des règles par liste" tabIndex={0}>
      <table>
        <thead><tr>
          <th scope="col">Liste</th><th scope="col">Total</th><th scope="col">Vérifiées</th>
          <th scope="col">Écartées</th><th scope="col">Correspondent à un lien</th>
        </tr></thead>
        <tbody>{rows.map(list => <tr key={list.label}>
          <th scope="row">{list.source ? <a href={list.source}>{list.label}</a> : list.label}</th>
          <td>{count(list.total)}</td><td>{count(list.checked)}</td>
          <td>{list.status === 'unavailable' ? 'Indisponible' : count(list.skipped)}
            {list.invalid > 0 && <small className="wr-coverage">{count(list.invalid)} invalides</small>}
            {list.limited > 0 && <small className="wr-coverage">{count(list.limited)} tests interrompus</small>}
          </td>
          <td>{count(list.matched)}</td>
        </tr>)}</tbody>
      </table>
    </div>}
    {scan?.editorial_coverage?.length > 0 && <details>
      <summary>Couverture des repères éditoriaux</summary>
      <ul>{scan.editorial_coverage.map(list => <li key={list.label}>
        <a href={list.source}>{list.label}</a>{' '}
        {list.status === 'unavailable' ? '· Indisponible' : `· ${count(list.matched_links)} lien(s) de l’article retrouvé(s)`}
        {list.status === 'stale' && ' · Dernière version disponible'}
      </li>)}</ul>
    </details>}
    {scan && <LinkResults key={scan.article_url} scan={scan} />}
  </>;
}

export async function requestScan(path = '', article) {
  const response = await fetch(`${API_BASE}/api/spam-scan${path}`, {
    method: 'POST',
    ...(article ? { headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ article }) } : {}),
  });
  const data = await response.json();
  if (!response.ok) throw new Error(typeof data.detail === 'string' ? data.detail : 'Contrôle des liens indisponible.');
  return data;
}

export default function LinkScan({ article, lists }) {
  const [scan, setScan] = useState(null);
  const [pending, setPending] = useState(false);
  const [error, setError] = useState('');

  async function checkLinks() {
    setPending(true);
    setError('');
    try {
      setScan(await requestScan(`/${encodeURIComponent(article.language)}/${article.article_revision}`));
    } catch (failure) {
      setError(failure.message);
    } finally {
      setPending(false);
    }
  }

  return <section aria-labelledby="wr-rules-title">
    <h4 id="wr-rules-title">Règles de blocage examinées</h4>
    <p>{scan
      ? 'Chaque règle qui correspond à un ou plusieurs liens est comptée une fois.'
      : 'Lancez le contrôle pour tester les règles complexes et consulter les repères éditoriaux.'}</p>
    <p><a href="/liens#catalogue">Consulter le catalogue des listes</a></p>
    {article.article_revision && <button type="button" onClick={checkLinks} disabled={pending}>
      {pending ? 'Contrôle en cours…' : scan ? 'Relancer le contrôle des liens' : 'Vérifier les liens de l’article'}
    </button>}
    {pending && <p role="status">WikiRepère vérifie les adresses et recherche les règles correspondantes.</p>}
    {error && <p role="alert">{error}</p>}
    <ScanResults scan={scan} lists={lists} />
  </section>;
}
