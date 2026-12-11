import React, { useEffect, useState } from 'react';
import { API_BASE } from '../services/api';
import './results/wikiRepereResults.css';
import '../styles/wikiRepereLive.css';

const signalNames = {
  reference_removed: 'Référence retirée',
  uncited_addition: 'Passage ajouté sans nouvelle référence',
  number_changed: 'Nombre ou date modifié',
  new_without_reference: 'Création sans référence repérée',
  listed_link: 'Lien correspondant à une règle de blocage',
  repeated_elsewhere: 'Passage ou lien retrouvé sur un autre article',
};
const kinds = { all: 'Tout', edit: 'Modifications', new: 'Créations' };
const fmt = new Intl.DateTimeFormat('fr', { timeStyle: 'short', timeZone: 'UTC' });
const hour = seconds => fmt.format(new Date(seconds * 1000));
const bucket = seconds => Math.floor(seconds / 300) * 300;
const diffLink = id => `https://fr.wikipedia.org/w/index.php?diff=${id}`;

function Heatmap({ feed, kind, active, onChange }) {
  const last = bucket(feed.updated);
  const starts = Array.from({ length: 12 }, (_, i) => last - (11 - i) * 300);
  const cells = new Map();
  for (const cell of feed.heatmap) {
    if (kind !== 'all' && kind !== cell.type) continue;
    const key = `${cell.signal}:${cell.start}`;
    cells.set(key, (cells.get(key) || 0) + cell.count);
  }
  const knownSince = Math.max(last - 3300, feed.observed_since || last);
  return <section className="wr-panel" aria-labelledby="wr-heat-title">
    <h2 id="wr-heat-title">Carte des signaux</h2>
    <p>Chaque case compte les modifications examinées où le signal a été repéré. Cliquez sur un chiffre pour ouvrir les diffs correspondants.</p>
    <div className="wr-table-wrap" tabIndex={0} role="region" aria-label="Carte des signaux par tranches de cinq minutes">
      <table className="wr-live-heat">
        <thead><tr><th scope="col">Signal</th>{starts.map(start => <th scope="col" key={start}>{hour(start)}</th>)}</tr></thead>
        <tbody>{Object.entries(signalNames).map(([signal, name]) => <tr key={signal}>
          <th scope="row">{name}</th>
          {starts.map(start => {
            const count = cells.get(`${signal}:${start}`) || 0;
            const selected = active?.signal === signal && active.start === start;
            return <td key={start} data-level={Math.min(count, 3)}>
              {count > 0 ? <button type="button" aria-pressed={selected}
                aria-label={`${name}, ${count} à ${hour(start)} UTC`}
                onClick={() => onChange(selected ? null : { signal, start })}>{count}</button>
                : start + 300 <= knownSince ? <span aria-label="Hors couverture">·</span> : <span aria-hidden="true">0</span>}
            </td>;
          })}
        </tr>)}</tbody>
      </table>
    </div>
  </section>;
}

function LiveEntry({ row }) {
  const [review, setReview] = useState(null);
  const [pending, setPending] = useState(false);
  async function reviewDiff() {
    setPending(true);
    try {
      const response = await fetch(`${API_BASE}/api/live/${row.id}/review`, { method: 'POST' });
      const outcome = await response.json();
      if (!response.ok) throw new Error(typeof outcome.detail === 'string' ? outcome.detail : 'Lecture indisponible.');
      setReview(outcome);
    } catch (error) {
      setReview({ error: error.message });
    } finally {
      setPending(false);
    }
  }
  return <li className="wr-live-entry">
    <div className="wr-live-entry-header">
      <div>
        <h3><a href={diffLink(row.id)}>{row.title}</a></h3>
        <time dateTime={new Date(row.timestamp * 1000).toISOString()}>{hour(row.timestamp)} UTC</time>
        {' · '}{row.type === 'new' ? 'Création' : 'Modification'}
      </div>
      <a href={diffLink(row.id)}>Voir le diff</a>
    </div>
    {row.signals.length > 0 ? <ul className="wr-live-signals">
      {row.signals.map(signal => <li key={signal}>{signalNames[signal]}</li>)}
    </ul> : <p>{row.status === 'reviewed' ? 'Aucun des signaux suivis' : row.status === 'unavailable' ? 'Diff indisponible' : 'Diff non examiné'}</p>}
    {row.related?.length > 0 && <p>Autres diffs : {row.related.map((item, index) =>
      <React.Fragment key={item.id}>{index > 0 && ' · '}<a href={diffLink(item.id)}>{item.title}</a></React.Fragment>)}</p>}
    {row.signals.length >= 2 && <button className="wr-text-button" type="button" onClick={reviewDiff}
      disabled={pending}>{pending ? 'Lecture en cours' : 'Examiner le changement avec Qwen'}</button>}
    {(pending || review) && <div className="wr-live-review" aria-live="polite">
      {pending ? <p>Lecture du diff public…</p> : review.error ? <p>{review.error}</p> :
        review.status === 'ok' ? <>
          <p><strong>{review.change}</strong></p><p>{review.question}</p>
          <blockquote>{review.quote}</blockquote>
          <p>Extrait du diff, côté {review.side}. Lecture proposée par {review.model}.</p>
        </> : <p>Le modèle n’a pas trouvé de preuve textuelle exploitable dans ce diff.</p>}
    </div>}
  </li>;
}

export default function LivePage() {
  const [feed, setFeed] = useState(null);
  const [error, setError] = useState(false);
  const [paused, setPaused] = useState(false);
  const [kind, setKind] = useState('all');
  const [onlySignals, setOnlySignals] = useState(true);
  const [active, setActive] = useState(null);
  useEffect(() => {
    if (paused) return;
    const controller = new AbortController();
    let timer;
    async function refresh() {
      try {
        const response = await fetch(`${API_BASE}/api/live`, { signal: controller.signal, cache: 'no-store' });
        if (!response.ok) throw new Error();
        const data = await response.json();
        if (!controller.signal.aborted) {
          setFeed(data);
          setError(false);
        }
      } catch {
        if (!controller.signal.aborted) setError(true);
      } finally {
        if (!controller.signal.aborted) timer = setTimeout(refresh, 12000);
      }
    }
    refresh();
    return () => { controller.abort(); clearTimeout(timer); };
  }, [paused]);
  const rows = (feed?.rows || []).filter(row => (kind === 'all' || kind === row.type)
    && (!onlySignals || row.signals.length > 0)
    && (!active || (active.start === bucket(row.timestamp) && row.signals.includes(active.signal))));
  return <article className="wr-report wr-live">
    <header className="wr-report-header">
      <div><h1>Observer Wikipédia en direct</h1>
        <p>Modifications et créations sur Wikipédia en français, hors robots signalés.</p></div>
      <a className="wr-action-link" href="/direct/methode">Comment ça marche ?</a>
    </header>
    <section className="wr-panel wr-live-status" aria-label="État du flux">
      <p>{paused ? 'Flux en pause' : error || feed?.status === 'unavailable' ? 'Flux indisponible ou en cours de démarrage' :
        feed ? 'Flux actif' : 'Chargement du flux'}</p>
      <button type="button" onClick={() => setPaused(value => !value)}>{paused ? 'Reprendre' : 'Mettre en pause'}</button>
      {feed?.updated && <p>Dernier relevé à {hour(feed.updated)} UTC. {feed.read} diffs examinés sur {feed.observed} modifications ou créations observées, sur l’heure écoulée au maximum.</p>}
    </section>
    <section className="wr-panel wr-live-filters" aria-label="Filtrer le flux">
      <label htmlFor="wr-live-kind">Afficher</label>
      <select id="wr-live-kind" value={kind} onChange={event => { setKind(event.target.value); setActive(null); }}>
        {Object.entries(kinds).map(([key, name]) => <option key={key} value={key}>{name}</option>)}
      </select>
      <label><input type="checkbox" checked={onlySignals} onChange={event => setOnlySignals(event.target.checked)} /> Avec un signal repéré</label>
    </section>
    {feed?.updated && <Heatmap feed={feed} kind={kind} active={active} onChange={setActive} />}
    <section className="wr-panel" aria-labelledby="wr-live-diffs">
      <h2 id="wr-live-diffs">Modifications et créations récentes</h2>
      {active && <p>{signalNames[active.signal]} · {hour(active.start)} UTC <button type="button" onClick={() => setActive(null)}>Effacer le filtre</button></p>}
      {rows.length ? <ul className="wr-live-list">{rows.slice(0, active ? rows.length : 100).map(row => <LiveEntry row={row} key={row.id} />)}</ul> :
        <p>{feed?.updated ? 'Aucun diff ne correspond à ces filtres dans la liste récente.' : 'En attente des premières données du flux.'}</p>}
    </section>
  </article>;
}

export function LiveMethod() {
  return <article className="wr-report">
    <header className="wr-report-header">
      <div><h1>Comment fonctionne la veille en direct ?</h1><p>Une lecture des diffs publics de Wikipédia en français.</p></div>
      <a href="/direct">Revenir au flux</a>
    </header>
    <section className="wr-panel">
      <h2>Les modifications affichées</h2>
      <p>Le flux EventStreams fournit les modifications et les créations de l’espace des articles. WikiRepère écarte les actions marquées comme provenant d’un robot. Le tableau conserve jusqu’à une heure de données, avec une sélection de diffs examinés.</p>
      <p>Les événements apparaissent après publication. Le flux peut contenir des changements que la patrouille a déjà relus.</p>
      <p>Le traitement lit au plus un diff toutes les huit secondes. Il privilégie les créations et les modifications d’au moins 40 octets d’écart. Les autres apparaissent dans le flux sans lecture de leur contenu. La carte compte les signaux observés par tranches de cinq minutes.</p>
    </section>
    <section className="wr-panel">
      <h2>Les raisons d’ouvrir un diff</h2>
      <ul>
        <li>Les différences de références et de nombres se calculent dans les lignes modifiées.</li>
        <li>Les liens ajoutés sont rapprochés des règles publiques prises en charge par WikiRepère.</li>
        <li>Un passage ou une adresse ajoutés à l’identique sur plusieurs articles examinés relient les diffs entre eux.</li>
      </ul>
      <p>À partir de deux signaux, une lecture facultative avec Qwen peut dégager une question à vérifier et l’appuyer sur une citation exacte du diff. FEVER a inspiré la distinction entre affirmation et preuve. La consultation des sources reste nécessaire pour établir les faits.</p>
      <a href="https://aclanthology.org/N18-1074/">Étude FEVER</a>
    </section>
    <section className="wr-panel">
      <h2>Les initiatives de la communauté</h2>
      <p>La patrouille RC et LiveRC permettent de relire les changements récents. Le Bulletin présente aussi des outils qui interviennent pendant la rédaction, comme Edit Check et TextMatch. Le projet Noël sans IA examine des sources en tenant compte du site et de la date de publication.</p>
      <ul>
        <li><a href="https://fr.wikipedia.org/wiki/Wikipédia:Patrouille_RC">Patrouille RC</a></li>
        <li><a href="https://fr.wikipedia.org/wiki/Wikipédia:Bulletin_des_patrouilleurs">Bulletin des patrouilleurs</a></li>
        <li><a href="https://fr.wikipedia.org/wiki/Wikipédia:Noël_sans_IA">Noël sans IA</a></li>
        <li><a href="https://wikitech.wikimedia.org/wiki/Event_Platform/EventStreams_HTTP_Service">Documentation d’EventStreams</a></li>
      </ul>
    </section>
  </article>;
}
