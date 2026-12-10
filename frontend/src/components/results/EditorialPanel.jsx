import React from 'react';

const stages = {
  collection: 'Révisions et références',
  enterprise: 'Compléments Enterprise',
  recurrences: 'Passages rapprochés par MiniLM',
  claims: 'Comparaison des passages par Lift Wing',
  discussions: 'Synthèses des discussions par Lift Wing',
};

const statuses = {
  unavailable: 'Indisponible', partial: 'Collecte partielle', not_applicable: 'Aucun élément à analyser',
  revision_mismatch: 'Révision différente',
};

const percent = new Intl.NumberFormat('fr', { style: 'percent', maximumFractionDigits: 1 });
const relations = { equivalent: 'Même affirmation selon le modèle', related: 'Même sujet selon le modèle',
  contradiction: 'Contradiction possible', uncertain: 'Relation incertaine' };

export function AnalysisStages({ progress, stages: current }) {
  const values = current || { collection: { done: progress, total: 100 } };
  return <ul className="wr-editorial-stages" aria-label="Progression des analyses">
    {Object.entries(values).map(([name, value]) => {
      const rate = value.total > 0 ? Math.floor(100 * value.done / value.total) : null;
      return <li key={name}>
        <span>{stages[name] || name}</span>
        {rate == null ? <small>Aucun élément</small> : <>
          <progress aria-label={stages[name] || name} value={value.done} max={value.total} />
          <small>{rate} % {current && '· ' + value.done + ' sur ' + value.total}</small>
        </>}
      </li>;
    })}
  </ul>;
}

function Proof({ item, tag }) {
  return <div className="wr-editorial-proof">
    <strong>{tag} · {item.title}</strong>
    <p>{item.text}</p>
    <a href={item.url}>Ouvrir le diff du {item.date.slice(0, 10)}</a>
  </div>;
}

function PairList({ pairs, exact = false }) {
  return <ul className="wr-editorial-pairs">{pairs.map(({ left, right, score, relation }) =>
    <li key={left.id + ':' + right.id}>
      <div className="wr-editorial-pair-title">
        <strong>{exact ? 'Même passage' : relations[relation] || 'Relation non établie'}</strong>
        {score != null && <span>Proximité {percent.format(score)}</span>}
      </div>
      <div className="wr-editorial-proof-grid"><Proof item={left} tag="A" /><Proof item={right} tag="B" /></div>
    </li>)}</ul>;
}

const signalLabels = {
  revertrisk: 'Risque de révocation',
  referencerisk: 'Risque de retrait d’une référence',
  referenceneed: 'Besoin de citations',
};

function Enterprise({ result }) {
  if (!result) return null;
  return <section className="wr-panel wr-editorial-subpanel" aria-label="Données de Wikimédia Enterprise">
    <h4>Références et signaux Enterprise</h4>
    {result.status !== 'ok' && <p>{statuses[result.status] || result.status}</p>}
    {result.status === 'revision_mismatch' && <p>Révision Enterprise {result.revision} · Révision analysée {result.expected_revision}</p>}
    {result.references != null && <p>{result.references} références structurées · révision {result.revision}</p>}
    {result.urls_in_both != null && <dl className="wr-editorial-inline">
      <div><dt>URL communes</dt><dd>{result.urls_in_both}</dd></div>
      <div><dt>Propres à MediaWiki</dt><dd>{result.urls_mediawiki_only}</dd></div>
      <div><dt>Propres à Enterprise</dt><dd>{result.urls_enterprise_only}</dd></div>
    </dl>}
    {Object.keys(result.signals || {}).length > 0 && <ul className="wr-editorial-stages">
      {Object.entries(result.signals).map(([key, score]) => <li key={key}>
        <span>{signalLabels[key]}</span>
        <meter aria-label={signalLabels[key]} min={0} max={1} value={score} />
        <small>{percent.format(score)}</small>
      </li>)}
    </ul>}
    {result.status === 'ok' && Object.keys(result.signals || {}).length === 0 && <p>Aucun score publié pour cette révision.</p>}
    {result.source && <a href={result.source}>Documentation Enterprise</a>}
  </section>;
}

function Discussion({ result }) {
  if (!result) return null;
  return <section className="wr-panel wr-editorial-subpanel" aria-label="Synthèse de discussion">
    <h4>Discussion · synthèse Lift Wing</h4>
    {result.status !== 'ok' && <p>{statuses[result.status] || result.status}</p>}
    {result.diffs_read != null && <p>{result.diffs_read} diffs publics utilisés</p>}
    {result.items?.length > 0 ? <ul>{result.items.map((item, index) => <li key={index}>
      <p>{item.text}</p>
      <ul>{item.evidence.map(evidence => <li key={evidence.url}><a href={evidence.url}>{evidence.title}</a></li>)}</ul>
    </li>)}</ul> : result.status === 'ok' && <p>Aucun argument éditorial explicite dans cet échantillon.</p>}
    {result.source && <a href={result.source}>Modèle et documentation</a>}
  </section>;
}

export default function EditorialPanel({ result, article }) {
  if (!result) return null;
  const page = result.articles.find(item => item.page_id === article?.page_id && item.language === article?.language);
  const claims = result.claims;
  return <section className="wr-editorial" aria-labelledby="wr-editorial-title">
    <header className="wr-editorial-header">
      <div><h3 id="wr-editorial-title">Ce qui circule entre les articles</h3>
        <p>Ajouts annulés comparés sur les articles de cette analyse.</p></div>
      <a href="/methode#analyses-complementaires">Comment lire ces résultats</a>
    </header>
    <dl className="wr-editorial-inline wr-editorial-totals">
      <div><dt>Passages comparés</dt><dd>{result.passages}</dd></div>
      <div><dt>Articles avec passages</dt><dd>{result.articles_with_passages}</dd></div>
      <div><dt>Paires identiques</dt><dd>{result.exact_count}</dd></div>
      <div><dt>Paires proposées à la lecture</dt><dd>{claims.items?.length || 0}</dd></div>
    </dl>
    <details className="wr-editorial-guide">
      <summary>Comment lire la carte</summary>
      <p>Les passages identiques viennent des diffs. MiniLM propose des rapprochements à partir du texte. Lift Wing indique une relation possible. Ouvrez les deux diffs pour vérifier le contexte et l’attribution.</p>
    </details>
    {result.articles_with_passages < 2 && <p>Pour comparer les articles, lancez une analyse avec plusieurs pages qui ont des ajouts annulés sur la période.</p>}
    {result.exact.length > 0 && <details open><summary>Passages identiques entre articles</summary><PairList pairs={result.exact} exact /></details>}
    {result.articles_with_passages >= 2 && <details open>
      <summary>Rapprochements et relation proposée</summary>
      <p>{claims.selection === 'minilm' ? 'Paires proposées par MiniLM et comparées par Qwen sur Lift Wing.'
        : 'Paires proposées par rapprochement des mots et comparées par Qwen sur Lift Wing.'}</p>
      {claims.status !== 'ok' && <p>{statuses[claims.status] || claims.status}</p>}
      <PairList pairs={claims.items || []} />
    </details>}
    {page && <div className="wr-editorial-proof-grid"><Enterprise result={page.enterprise} /><Discussion result={page.discussion} /></div>}
  </section>;
}
