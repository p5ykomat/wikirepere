import React, { useEffect, useImperativeHandle, useRef, useState } from 'react';
import { API_BASE } from '../services/api';

const LANGUAGES = {
  fr: 'Français', en: 'Anglais', de: 'Allemand', it: 'Italien', es: 'Espagnol', ca: 'Catalan',
  pt: 'Portugais', et: 'Estonien', lv: 'Letton', lt: 'Lituanien', ro: 'Roumain', uk: 'Ukrainien',
  be: 'Biélorusse', ru: 'Russe', nl: 'Néerlandais', da: 'Danois', sv: 'Suédois', no: 'Norvégien',
  fi: 'Finnois', is: 'Islandais', pl: 'Polonais', cs: 'Tchèque', sk: 'Slovaque', hu: 'Hongrois',
  sl: 'Slovène', hr: 'Croate', bg: 'Bulgare', sr: 'Serbe', sh: 'Serbo-croate', mk: 'Macédonien',
  el: 'Grec', tr: 'Turc', ka: 'Géorgien', he: 'Hébreu', ar: 'Arabe', arz: 'Arabe égyptien',
  fa: 'Persan', hi: 'Hindi', id: 'Indonésien', ceb: 'Cebuano', zh: 'Chinois', ja: 'Japonais',
};

const wikiHost = /^[a-z0-9]+(?:-[a-z0-9]+)*(?:\.m)?\.wikipedia\.org$/;
const hasUrl = value => /^https?:\/\//i.test(value.trim());
const isoDate = date => date.toISOString().slice(0, 10);

function lastDays(days) {
  const end = new Date();
  end.setUTCDate(end.getUTCDate() - 1);
  const start = new Date(end);
  start.setUTCDate(start.getUTCDate() - days + 1);
  return { start: isoDate(start), end: isoDate(end) };
}

function articleUrl({ value, language }) {
  const text = value.trim();
  if (hasUrl(text)) {
    const url = new URL(text);
    if (!wikiHost.test(url.hostname) || !url.pathname.startsWith('/wiki/') || url.username || url.port) {
      throw new Error('Utilisez une URL d’article Wikipédia ou un titre.');
    }
    return url.href;
  }
  return `https://${language}.wikipedia.org/wiki/${encodeURIComponent(text.replace(/\s+/g, '_'))}`;
}

function ArticleField({ row, position, update, remove }) {
  const [suggestions, setSuggestions] = useState([]);
  const url = hasUrl(row.value);
  const inputId = `wr-article-${row.id}`;

  useEffect(() => {
    const query = row.value.trim();
    if (url || query.length < 2) {
      setSuggestions([]);
      return undefined;
    }
    const controller = new AbortController();
    const timer = setTimeout(async () => {
      try {
        const params = new URLSearchParams({ action: 'opensearch', search: query, limit: 5, namespace: 0, origin: '*', format: 'json' });
        const response = await fetch(`https://${row.language}.wikipedia.org/w/api.php?${params}`, { signal: controller.signal });
        if (response.ok) {
          const data = await response.json();
          if (!controller.signal.aborted) setSuggestions(Array.isArray(data[1]) ? data[1] : []);
        }
      } catch {
        if (!controller.signal.aborted) setSuggestions([]);
      }
    }, 350);
    return () => {
      clearTimeout(timer);
      controller.abort();
    };
  }, [row.value, row.language, url]);

  return (
    <div className="wr-article-field">
      <div className="wr-article-fields">
        <div className="wr-field-control">
          <label htmlFor={inputId}>{position === 0 ? 'Titre ou URL Wikipédia' : `Article ${position + 1}`}</label>
          <input id={inputId} type="text" value={row.value}
            onChange={event => update(row.id, 'value', event.target.value)}
            list={`${inputId}-suggestions`} placeholder={position === 0 ? 'Par exemple, Marie Curie' : 'Titre ou URL Wikipédia'}
            required={position === 0} maxLength={500} autoComplete="off" />
          <datalist id={`${inputId}-suggestions`}>
            {suggestions.map(title => <option key={title} value={title} />)}
          </datalist>
        </div>
        <div className="wr-field-control">
          <label htmlFor={`${inputId}-language`}>Langue du titre</label>
          <select id={`${inputId}-language`} value={url ? '' : row.language} disabled={url}
            onChange={event => update(row.id, 'language', event.target.value)}>
            {url && <option value="">Détectée par l’URL</option>}
            {Object.entries(LANGUAGES).map(([code, label]) => <option key={code} value={code}>{label}</option>)}
          </select>
        </div>
      </div>
      {position > 0 && <button className="wr-text-button" type="button" onClick={() => remove(row.id)}>Retirer l’article {position + 1}</button>}
    </div>
  );
}

export default function ConfigurationPage({
  isAnalyzing, onAnalysisStart, onAnalysisComplete, onAnalysisError, onProgressUpdate, runAnalysisRef,
}) {
  const [rows, setRows] = useState([{ id: 1, value: '', language: 'fr' }]);
  const [period, setPeriod] = useState(() => lastDays(90));
  const [referencePeriod, setReferencePeriod] = useState(null);
  const [enrichments, setEnrichments] = useState(true);
  const [error, setError] = useState('');
  const nextId = useRef(2);
  const active = useRef(null);

  useEffect(() => {
    const controller = new AbortController();
    fetch(`${API_BASE}/api/reference-period`, { signal: controller.signal })
      .then(response => response.ok ? response.json() : null)
      .then(data => { if (!controller.signal.aborted) setReferencePeriod(data?.period ?? null); })
      .catch(() => {});
    return () => {
      controller.abort();
      active.current?.abort();
    };
  }, []);

  function update(id, field, value) {
    setRows(current => current.map(row => row.id === id ? { ...row, [field]: value } : row));
  }

  async function submit(event, request = { rows, period, enrichments }) {
    event?.preventDefault();
    let pages;
    try {
      pages = request.rows.filter(row => row.value.trim()).map(articleUrl);
      if (!pages.length) throw new Error('Indiquez au moins un article.');
      if (request.period.start > request.period.end) throw new Error('La date de début doit précéder ou égaler la date de fin.');
    } catch (validation) {
      setError(validation.message);
      return;
    }
    setError('');
    active.current?.abort();
    const controller = new AbortController();
    active.current = controller;
    onAnalysisStart();

    try {
      const response = await fetch(`${API_BASE}/api/analyze`, {
        method: 'POST', signal: controller.signal,
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ pages, start_date: request.period.start, end_date: request.period.end, enrichments: request.enrichments }),
      });
      const task = await response.json();
      if (!response.ok) throw new Error(typeof task.detail === 'string' ? task.detail : 'Vérifiez les articles et les dates.');
      let failedPolls = 0;

      async function poll() {
        if (controller.signal.aborted) return;
        try {
          const response = await fetch(`${API_BASE}/api/tasks/${task.task_id}`, { signal: controller.signal });
          if (!response.ok) throw new Error(String(response.status));
          const current = await response.json();
          failedPolls = 0;
          onProgressUpdate(Math.floor(100 * (current.processed_pages || 0) / pages.length), current.stages);
          if (current.status === 'completed' && current.results) onAnalysisComplete(current.results);
          else if (current.status === 'error') onAnalysisError(current.error || 'L’analyse a été interrompue.');
          else setTimeout(poll, 2000);
        } catch {
          if (controller.signal.aborted) return;
          failedPolls += 1;
          if (failedPolls < 5) setTimeout(poll, 5000);
          else onAnalysisError('Le suivi de cette analyse est temporairement indisponible.');
        }
      }
      poll();
    } catch (failure) {
      if (!controller.signal.aborted) onAnalysisError(failure.message);
    }
  }

  useImperativeHandle(runAnalysisRef, () => (articles, dates, includeEnrichments) => {
    const newRows = articles.map(article => ({
      id: nextId.current++, value: article.article_url || article.title, language: article.language,
    }));
    setRows(newRows);
    setPeriod(dates);
    setEnrichments(includeEnrichments);
    return submit(null, { rows: newRows, period: dates, enrichments: includeEnrichments });
  });

  return (
    <form className="wr-setup" aria-labelledby="wr-setup-title" onSubmit={submit}>
      <h2 id="wr-setup-title">Nouvelle analyse</h2>
      <fieldset disabled={isAnalyzing}>
        <legend>Articles</legend>
        {rows.map((row, position) => <ArticleField key={row.id} row={row} position={position} update={update}
          remove={id => setRows(current => current.filter(item => item.id !== id))} />)}
        {rows.length < 5 && <button className="wr-text-button" type="button" onClick={() => {
          const id = nextId.current++;
          setRows(current => [...current, { id, value: '', language: 'fr' }]);
        }}>Ajouter un article</button>}
      </fieldset>
      <fieldset disabled={isAnalyzing}>
        <legend>Période d’observation <span>UTC</span></legend>
        <div className="wr-date-fields">
          <div className="wr-field-control">
            <label htmlFor="wr-period-start">Du</label>
            <input id="wr-period-start" type="date" required value={period.start} max={period.end}
              onChange={event => setPeriod({ ...period, start: event.target.value })} />
          </div>
          <div className="wr-field-control">
            <label htmlFor="wr-period-end">Au</label>
            <input id="wr-period-end" type="date" required value={period.end} min={period.start} max={isoDate(new Date())}
              onChange={event => setPeriod({ ...period, end: event.target.value })} />
          </div>
        </div>
        <div className="wr-presets">
          {[7, 30, 90, 180, 365].map(days => <button key={days} type="button" onClick={() => setPeriod(lastDays(days))}>{days} jours</button>)}
          <button type="button" onClick={() => setPeriod(current => ({ ...current, end: isoDate(new Date()) }))}>Inclure aujourd’hui</button>
          {referencePeriod && <button type="button" onClick={() => setPeriod(referencePeriod)}>Période des corpus</button>}
        </div>
      </fieldset>
      <fieldset disabled={isAnalyzing}>
        <legend>Analyses complémentaires</legend>
        <label className="wr-editorial-option"><input type="checkbox" checked={enrichments}
          onChange={event => setEnrichments(event.target.checked)} />
          Comparer les passages, lire les discussions et vérifier les références avec Enterprise
        </label>
      </fieldset>
      {error && <p className="wr-form-error" role="alert">{error}</p>}
      <button className="wr-submit" type="submit" disabled={isAnalyzing}>
        {isAnalyzing ? 'Analyse en cours' : 'Analyser'}
      </button>
    </form>
  );
}
