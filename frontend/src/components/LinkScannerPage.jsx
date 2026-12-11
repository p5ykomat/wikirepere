import React, { useEffect, useRef, useState } from 'react';
import { API_BASE } from '../services/api';
import { requestScan, ScanResults } from './results/LinkScan';
import './results/wikiRepereResults.css';

const groups = [
  ['blocking', 'Règles de blocage'],
  ['exception', 'Exceptions au filtre anti-spam'],
  ['editorial', 'Repères éditoriaux'],
  ['watch', 'Demandes d’intervention suivies'],
];
const scopes = {
  local: 'Wikipédia de l’article · Relevé quotidien sur Wikipédia en français',
  global: 'Wikimédia',
  fr: 'Wikipédia en français',
  en: 'Repère issu de Wikipédia en anglais',
};
const numbers = new Intl.NumberFormat('fr');
const dates = new Intl.DateTimeFormat('fr', { dateStyle: 'medium', timeStyle: 'short', timeZone: 'UTC' });

function Catalog({ sources }) {
  return <section className="wr-panel" id="catalogue">
    <h2>Catalogue des listes</h2>
    <p>WikiRepère vérifie les listes chaque jour. Les règles de blocage et leurs exceptions sont aussi relues à chaque scan.</p>
    {sources === null && <p role="status">Chargement du catalogue…</p>}
    {sources === false && <p role="alert">Catalogue indisponible. Rechargez la page pour réessayer.</p>}
    {sources && groups.map(([kind, heading]) => {
      const entries = sources.filter(source => source.kind === kind);
      if (!entries.length) return null;
      return <section key={kind} className="wr-source-group">
        <h3>{heading}</h3>
        <div className="wr-source-grid">{entries.map(source => <article key={source.key}>
          <h4><a href={source.url}>{source.label}</a></h4>
          <p>{scopes[source.scope]}</p>
          {source.total != null && <p>{numbers.format(source.total)} {kind === 'editorial' ? 'entrées' : 'règles'}</p>}
          {source.checked_at
            ? <p>{source.status === 'ok' ? 'Vérifié le' : 'Dernière tentative le'} <time dateTime={source.checked_at}>{dates.format(new Date(source.checked_at))} UTC</time></p>
            : <p>En attente du premier relevé</p>}
          {source.status === 'stale' && <p>Dernière vérification en échec. Version du <time dateTime={source.verified_at}>{dates.format(new Date(source.verified_at))} UTC</time>.</p>}
          {source.status === 'unavailable' && <p>Liste indisponible</p>}
          {source.version_url && <a href={source.version_url}>Ouvrir la version relevée</a>}
          {source.publications.length > 0 && <details>
            <summary>Voir les publications du calendrier</summary>
            <ul>{source.publications.map(entry => <li key={entry.source}>
              <time dateTime={entry.date}>{new Date(entry.date + 'T12:00:00Z').toLocaleDateString('fr-FR', { timeZone: 'UTC' })}</time>{' '}
              <a href={entry.source}>{entry.name}</a>
            </li>)}</ul>
          </details>}
          {source.history.length > 0 && <details>
            <summary>Voir les changements relevés</summary>
            <ul>{source.history.map(change => <li key={change.observed_at}>
              <time dateTime={change.observed_at}>{dates.format(new Date(change.observed_at))} UTC</time>
              {change.previous_revision
                ? <> · <a href={new URL(`/w/index.php?diff=${change.revision}&oldid=${change.previous_revision}`, source.url).href}>Voir la modification</a>
                    {change.added != null && <> · {numbers.format(change.added)} ajout(s), {numbers.format(change.removed)} retrait(s)</>}
                  </>
                : ' · Relevé initial'}
            </li>)}</ul>
          </details>}
        </article>)}</div>
      </section>;
    })}
    <details className="wr-source-guide">
      <summary>Trouver ou proposer une liste</summary>
      <p>Consultez le <a href="https://meta.wikimedia.org/wiki/Blacklists">répertoire des listes de blocage sur Meta-Wiki</a> et les <a href="https://fr.wikipedia.org/wiki/Discussion_Wikipédia:Observatoire_des_sources">discussions de l’Observatoire des sources</a>.</p>
      <p>Pour proposer une intégration, fournissez l’adresse publique de la liste, qui la maintient, les wikis concernés, sa licence et deux exemples d’entrées. L’équipe de WikiRepère vérifie le format et la portée avant d’activer le suivi.</p>
      <a href="https://gitlab.wikimedia.org/toolforge-repos/wikirepere">Contribuer à WikiRepère sur GitLab Wikimédia</a>
    </details>
  </section>;
}

export default function LinkScannerPage() {
  const [article, setArticle] = useState('');
  const [sources, setSources] = useState(null);
  const [scan, setScan] = useState(null);
  const [pending, setPending] = useState(false);
  const [error, setError] = useState('');
  const heading = useRef(null);

  useEffect(() => {
    const request = new AbortController();
    fetch(`${API_BASE}/api/public-sources`, { signal: request.signal })
      .then(response => {
        if (!response.ok) throw new Error();
        return response.json();
      })
      .then(data => setSources(data.sources))
      .catch(() => { if (!request.signal.aborted) setSources(false); });
    return () => request.abort();
  }, []);

  useEffect(() => {
    if (scan) heading.current?.focus();
  }, [scan]);

  async function submit(event) {
    event.preventDefault();
    setPending(true);
    setError('');
    setScan(null);
    try {
      setScan(await requestScan('', article.trim()));
    } catch (failure) {
      setError(failure.message);
    } finally {
      setPending(false);
    }
  }

  return <article className="wr-report wr-source-page" aria-labelledby="wr-link-scanner-title">
    <header className="wr-report-header">
      <div>
        <h1 id="wr-link-scanner-title">Scanner les liens d’un article</h1>
        <p>Vérifiez les adresses citées dans l’article et ses notes. Ouvrez la règle ou la fiche qui correspond à chaque lien.</p>
      </div>
      <a href="#catalogue">Consulter le catalogue</a>
    </header>
    <form className="wr-setup wr-source-form" onSubmit={submit}>
      <div className="wr-field-control">
        <label htmlFor="wr-link-article">Titre ou URL d’un article Wikipédia</label>
        <input id="wr-link-article" value={article} onChange={event => setArticle(event.target.value)} placeholder="Marie Curie" required maxLength={2048} />
      </div>
      <button className="wr-submit" type="submit" disabled={pending || !article.trim()}>Scanner les liens</button>
      {pending && <p role="status">Contrôle des liens et recherche des règles en cours…</p>}
      {error && <p className="wr-form-error" role="alert">{error}</p>}
    </form>
    {scan && <section className="wr-panel" aria-labelledby="wr-link-results">
      <h2 id="wr-link-results" ref={heading} tabIndex={-1}>{scan.title || 'Liens contrôlés'}</h2>
      <p><a href={scan.article_url}>Ouvrir la révision Wikipédia contrôlée</a></p>
      <ScanResults scan={scan} />
    </section>}
    <Catalog sources={sources} />
    <p><a href="/methode#sources-des-regles">Comprendre le contrôle des liens</a></p>
  </article>;
}
