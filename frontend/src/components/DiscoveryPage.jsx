import React, { useEffect, useRef, useState } from 'react';
import { API_BASE } from '../services/api';
import { AnalysisStages, PairList } from './results/EditorialPanel';
import './results/wikiRepereResults.css';

function daysAgo(days) {
  const date = new Date();
  date.setUTCDate(date.getUTCDate() - days);
  return date.toISOString().slice(0, 10);
}

function DiscoveryReport({ report, onTrack }) {
  const { coverage, claims } = report;
  return <section className="wr-editorial" aria-labelledby="discovery-report">
    <header className="wr-editorial-header">
      <div>
        <h2 id="discovery-report">Passages retrouvés sur plusieurs articles</h2>
        <p>Du {report.period.start} au {report.period.end} · Analyse au {report.observed_until.slice(0, 16).replace('T', ' ')} UTC</p>
      </div>
    </header>
    <dl className="wr-editorial-inline wr-editorial-totals">
      <div><dt>Modifications lues</dt><dd>{coverage.read_diffs} / {coverage.selected_diffs}</dd></div>
      <div><dt>Extraits analysables</dt><dd>{report.passages}</dd></div>
      <div><dt>Articles avec extrait</dt><dd>{report.articles_with_passages}</dd></div>
      <div><dt>Paires identiques</dt><dd>{report.exact_count}</dd></div>
    </dl>
    {coverage.failed_windows > 0 && <p>Collecte partielle. {coverage.failed_windows} créneaux sur {coverage.windows} indisponibles.</p>}
    {report.articles_with_passages < 2 && <p>La collecte n’a pas trouvé d’extraits exploitables sur au moins deux articles. Choisissez une période plus large ou différente.</p>}
    {report.exact.length > 0 && <details open>
      <summary>Passages identiques{report.exact.length < report.exact_count && ` · ${report.exact.length} paires affichées`}</summary>
      <PairList pairs={report.exact} exact onTrack={onTrack} />
    </details>}
    {report.articles_with_passages >= 2 && <section aria-label="Rapprochements proposés">
      <h3>Passages proches</h3>
      <p>{claims.selection === 'minilm' ? 'Paires proposées par MiniLM.' : 'MiniLM indisponible. Recherche à partir des mots en commun.'}
        {claims.items.length > 0 && (claims.status === 'ok' ? ' Qwen propose une relation pour chaque paire.' :
          ' Relations proposées par Qwen partiellement ou totalement indisponibles.')}</p>
      {claims.items.length > 0 ? <PairList pairs={claims.items} onTrack={onTrack} /> : <p>Aucun autre rapprochement retenu dans cet échantillon.</p>}
    </section>}
  </section>;
}

const eventLabels = { exact: 'Même formulation', equivalent: 'Même affirmation selon Qwen',
  related: 'Même sujet selon Qwen', contradiction: 'Contradiction possible', uncertain: 'Relation incertaine',
  added: 'Lien ajouté dans le diff', removed: 'Lien retiré dans le diff' };

function TrackingSubject({ report, kind, value, presence }) {
  const isExcerpt = kind === 'excerpt';
  const signal = report.signals[kind];
  const today = report.days.at(-1);
  const count = day => day[`${kind}_articles`];
  const max = Math.max(1, ...report.days.map(count));
  return <section className="wr-editorial wr-tracking-subject">
    <h3>{isExcerpt ? 'Réapparitions de l’extrait' : 'Circulation du lien'}</h3>
    {isExcerpt ? <blockquote>{value}</blockquote> : <p className="wr-tracking-address">{value}</p>}
    <p>{signal.comparable ? (signal.increase
      ? `Hausse repérée dans l’échantillon. ${count(today)} articles le ${today.day}, contre une médiane de ${signal.baseline} les trois jours de référence.`
      : `${count(today)} articles le ${today.day}. Médiane les trois jours de référence : ${signal.baseline}.`)
      : 'Couverture inégale. Les chiffres par jour restent consultables.'}</p>
    <p>{isExcerpt ? 'Articles avec la même formulation ou une reformulation jugée équivalente.' : 'Articles où le lien a été ajouté dans un diff examiné.'}</p>
    <ul className="wr-editorial-stages" aria-label="Articles repérés par jour">
      {report.days.map(day => <li key={day.day}>
        <span>{day.day} {day === today && '· Journée étudiée'}</span>
        <meter aria-label={`Articles repérés le ${day.day}`} min="0" max={max} value={count(day)} />
        <small>{count(day)} · {day.checked}/{day.selected} diffs lus</small>
      </li>)}
    </ul>
    <details open>
      <summary>{isExcerpt ? 'Formulations retrouvées dans des révisions actuelles' : 'Articles qui citent actuellement cette adresse'}</summary>
      {presence.status !== 'ok' && <p>{presence.status === 'unavailable' ? 'Recherche indisponible.' : 'Recherche partielle.'}</p>}
      {presence.pages.length > 0 ? <ul>{presence.pages.map(page => <li key={page.url}><a href={page.url}>{page.title}</a></li>)}</ul> :
        presence.status !== 'unavailable' && <p>Aucun résultat dans les pages vérifiées.</p>}
    </details>
    <details>
      <summary>Voir les modifications et leurs preuves</summary>
      {report.days.slice().reverse().map(day => {
        const events = day[`${kind}_events`];
        return events.length > 0 && <div key={day.day}>
          <h4>{day.day}</h4>
          <ul>{events.map(event => <li key={event.id || event.revision}>
            <a href={event.url}>{event.title} · Voir la modification</a>
            <p>{eventLabels[event.relation || event.direction] || 'Relation à vérifier'}</p>
            {event.text && <blockquote>{event.text}</blockquote>}
          </li>)}</ul>
        </div>;
      })}
      {report.days.every(day => !day[`${kind}_events`].length) && <p>Aucune correspondance dans les modifications examinées.</p>}
    </details>
  </section>;
}

function TrackingReport({ report }) {
  return <section className="wr-panel" aria-labelledby="tracking-report">
    <h2 id="tracking-report">Suivi sur Wikipédia en français</h2>
    <p>La journée étudiée est comparée aux mêmes jours des trois semaines précédentes, sur un échantillon de modifications publiques.</p>
    {report.excerpt && <TrackingSubject report={report} kind="excerpt" value={report.excerpt} presence={report.current_excerpt} />}
    {report.link && <TrackingSubject report={report} kind="link" value={report.link} presence={report.current_link} />}
  </section>;
}

export default function DiscoveryPage() {
  const [start, setStart] = useState(() => daysAgo(7));
  const [end, setEnd] = useState(() => daysAgo(1));
  const [following, setFollowing] = useState(false);
  const [excerpt, setExcerpt] = useState('');
  const [link, setLink] = useState('');
  const formRef = useRef(null);
  const [taskId, setTaskId] = useState(() => new URLSearchParams(window.location.search).get('analyse'));
  const [task, setTask] = useState(null);
  const [pollVersion, setPollVersion] = useState(0);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState('');
  const busy = submitting || Boolean(taskId && !error && !['completed', 'error'].includes(task?.status));

  useEffect(() => {
    if (!taskId) return;
    const controller = new AbortController();
    let timer;
    let failures = 0;
    async function poll() {
      try {
        const response = await fetch(`${API_BASE}/api/tasks/${encodeURIComponent(taskId)}`, { signal: controller.signal });
        if (response.status === 404) {
          setError('Cette analyse a expiré. Lancez une nouvelle recherche.');
          return;
        }
        if (!response.ok) throw new Error();
        const current = await response.json();
        if (controller.signal.aborted) return;
        if (current.request?.mode !== 'discovery') {
          setError('Cette analyse ne correspond pas au module de découverte.');
          return;
        }
        failures = 0;
        setTask(current);
        if (!['completed', 'error'].includes(current.status)) timer = setTimeout(poll, 2500);
      } catch {
        if (controller.signal.aborted) return;
        if (++failures < 5) timer = setTimeout(poll, 3000);
        else setError('Le suivi est indisponible. Actualisez cette page pour reprendre le suivi.');
      }
    }
    poll();
    return () => {
      controller.abort();
      clearTimeout(timer);
    };
  }, [taskId, pollVersion]);

  async function submit(event) {
    event.preventDefault();
    setError('');
    if (following && !excerpt.trim() && !link.trim()) {
      setError('Indiquez un extrait ou une adresse à suivre.');
      return;
    }
    setSubmitting(true);
    try {
      const response = await fetch(`${API_BASE}/api/discover`, {
        method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(following
          ? { start_date: end, end_date: end, excerpt: excerpt.trim(), link: link.trim() }
          : { start_date: start, end_date: end }),
      });
      const data = await response.json();
      if (!response.ok) throw new Error(typeof data.detail === 'string' ? data.detail : 'Vérifiez les dates.');
      setTask(null);
      const url = new URL(window.location.href);
      url.searchParams.set('analyse', data.task_id);
      window.history.replaceState(null, '', url);
      setTaskId(data.task_id);
      setPollVersion(version => version + 1);
    } catch (failure) {
      setError(failure.message || 'Impossible de lancer la recherche.');
    } finally {
      setSubmitting(false);
    }
  }

  function followExcerpt(text) {
    setFollowing(true);
    setExcerpt(text);
    setEnd(daysAgo(1));
    formRef.current?.scrollIntoView({ block: 'start' });
  }

  return <article className="wr-report">
    <header className="wr-report-header">
      <div>
        <h1>Découvrir des passages récurrents</h1>
        <p>Choisissez une période. WikiRepère repère les articles à partir des modifications annulées sur Wikipédia en français.</p>
      </div>
      <a href="/methode#decouverte">Comprendre la recherche</a>
    </header>
    <form ref={formRef} className="wr-panel" onSubmit={submit}>
      <fieldset disabled={busy}>
        <legend>Type de recherche</legend>
        <div className="wr-tracking-options">
          <label><input type="radio" name="discovery-mode" checked={!following} onChange={() => { setFollowing(false); setEnd(daysAgo(1)); }} /> Découvrir des passages</label>
          <label><input type="radio" name="discovery-mode" checked={following} onChange={() => { setFollowing(true); setEnd(daysAgo(1)); }} /> Suivre un extrait ou une adresse</label>
        </div>
        {following ? <>
          <p>Indiquez un extrait déjà public, une adresse Web ou les deux. La recherche inclut aussi des ajouts encore visibles.</p>
          <label className="wr-field-control">Extrait public (8 mots minimum)
            <textarea value={excerpt} maxLength={420} rows={3} onChange={event => setExcerpt(event.target.value)} />
          </label>
          <label className="wr-field-control">Adresse Web exacte
            <input type="url" maxLength={1024} value={link} placeholder="https://…" onChange={event => setLink(event.target.value)} />
          </label>
        </> : <p>Jusqu’à 7 jours dans les 30 derniers jours. La collecte examine un échantillon de modifications publiques.</p>}
        <div className="wr-article-fields">
          {!following && <label>Début · UTC <input type="date" required min={daysAgo(29)} max={end} value={start} onChange={event => setStart(event.target.value)} /></label>}
          <label>{following ? 'Journée étudiée · UTC' : 'Fin · UTC'} <input type="date" required min={following ? daysAgo(8) : start}
            max={daysAgo(following ? 1 : 0)} value={end} onChange={event => setEnd(event.target.value)} /></label>
        </div>
        <button type="submit">{following ? 'Lancer le suivi' : 'Rechercher les rapprochements'}</button>
      </fieldset>
    </form>
    {busy && <section className="wr-panel" aria-live="polite">
      <h2>{task?.status === 'running' ? 'Collecte en cours' : 'Recherche en attente'}</h2>
      {task?.stages && <AnalysisStages stages={task.stages} />}
    </section>}
    {(error || task?.status === 'error') && <p role="alert">{error || task.error}</p>}
    {task?.status === 'completed' && (task.results.mode === 'tracking' ? <TrackingReport report={task.results} /> :
      <DiscoveryReport report={task.results} onTrack={followExcerpt} />)}
  </article>;
}
