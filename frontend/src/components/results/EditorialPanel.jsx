import React from 'react';

const stages = {
  collection: 'Révisions et références',
  enterprise: 'Compléments Enterprise',
  recurrences: 'Passages rapprochés par MiniLM',
  claims: 'Comparaison des passages par Lift Wing',
  discussions: 'Synthèses des discussions par Lift Wing',
  comparison: 'Comparaison des extraits',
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

function Proof({ item, tag, onTrack }) {
  return <div className="wr-editorial-proof">
    <strong>{tag} · {item.title}</strong>
    <p>{item.text}</p>
    <a href={item.url}>Ouvrir le diff du {item.date.slice(0, 10)}</a>
    {onTrack && <button type="button" className="wr-text-button" onClick={() => onTrack(item.text)}>Suivre cet extrait</button>}
  </div>;
}

export function PairList({ pairs, exact = false, onTrack }) {
  return <ul className="wr-editorial-pairs">{pairs.map(({ left, right, score, relation }) =>
    <li key={left.id + ':' + right.id}>
      <div className="wr-editorial-pair-title">
        <strong>{exact ? 'Même passage' : relations[relation] || 'Relation non établie'}</strong>
        {score != null && <span>Proximité {percent.format(score)}</span>}
      </div>
      <div className="wr-editorial-proof-grid"><Proof item={left} tag="A" onTrack={onTrack} /><Proof item={right} tag="B" onTrack={onTrack} /></div>
    </li>)}</ul>;
}

const signalLabels = {
  revertrisk: 'Risque de révocation',
  referencerisk: 'Risque de retrait d’une référence',
  referenceneed: 'Besoin de citations',
};

function Enterprise({ result }) {
  if (!result) return null;
  return <details className="wr-panel wr-editorial-subpanel">
    <summary>Données techniques de Wikimédia Enterprise</summary>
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
  </details>;
}

function Discussion({ result }) {
  if (!result) return null;
  return <section className="wr-panel wr-editorial-subpanel" aria-label="Synthèse de discussion">
    <h3>Synthèse de la discussion par Qwen</h3>
    {result.status !== 'ok' && <p>{statuses[result.status] || result.status}</p>}
    {result.diffs_read != null && <p>Cette synthèse repose sur {result.diffs_read} modification{result.diffs_read === 1 ? '' : 's'} publique{result.diffs_read === 1 ? '' : 's'}
      {result.talk_edits != null && ` sur ${result.talk_edits} relevée${result.talk_edits === 1 ? '' : 's'} dans la période`}
      {result.threads_selected != null && `, dans ${result.threads_selected} fil${result.threads_selected === 1 ? '' : 's'} sélectionné${result.threads_selected === 1 ? '' : 's'}`}. Pour l’ensemble des échanges, consultez la page de discussion.</p>}
    {result.items?.length > 0 ? <ul>{result.items.map((item, index) => <li key={index}>
      <p>{item.text}</p>
      <ul>{item.evidence.map(evidence => <li key={evidence.url}><a href={evidence.url}>{evidence.title}</a></li>)}</ul>
    </li>)}</ul> : result.status === 'ok' && <p>Aucun argument éditorial explicite dans cet échantillon.</p>}
    {result.talk_url && <a href={result.talk_url}>Ouvrir la discussion complète</a>}
  </section>;
}

export default function EditorialPanel({ result, article, pages }) {
  if (article) {
    const page = result?.articles.find(item => item.page_id === article.page_id && item.language === article.language);
    return page ? <section className="wr-editorial" aria-label="Analyses complémentaires de l’article">
      <Discussion result={page.discussion} /><Enterprise result={page.enterprise} />
    </section> : null;
  }
  if (!result) return <section className="wr-panel"><h3>Comparer les articles</h3>
    <p>Pour rechercher des passages communs, activez les analyses complémentaires avant de lancer une nouvelle analyse.</p>
  </section>;
  const claims = result.claims;
  return <section className="wr-editorial" aria-labelledby="wr-editorial-title">
    <header className="wr-editorial-header">
      <div><h3 id="wr-editorial-title">Comparer les articles</h3>
        <p>{pages.map(page => page.title).join(' · ')}</p>
        <p>Le modèle compare automatiquement les passages ajoutés puis annulés sur la période.</p></div>
      <a href="/methode#analyses-complementaires">Comment lire ces résultats</a>
    </header>
    <dl className="wr-editorial-inline wr-editorial-totals">
      <div><dt>Extraits analysables</dt><dd>{result.passages}</dd></div>
      <div><dt>Articles avec passages</dt><dd>{result.articles_with_passages}</dd></div>
      <div><dt>Paires identiques</dt><dd>{result.exact_count}</dd></div>
      <div><dt>Paires proposées à la lecture</dt><dd>{claims.items?.length || 0}</dd></div>
    </dl>
    <details className="wr-editorial-guide">
      <summary>Comment lire la carte</summary>
      <p>Les passages identiques viennent des diffs. MiniLM propose des rapprochements à partir du texte. Lift Wing indique une relation possible. Ouvrez les deux diffs pour vérifier le contexte et l’attribution.</p>
    </details>
    {result.articles_with_passages < 2 && <p>La collecte a trouvé des extraits exploitables sur {result.articles_with_passages} article{result.articles_with_passages === 1 ? '' : 's'}. Il en faut sur au moins deux pour les comparer. Vous pouvez élargir la période dans le formulaire.</p>}
    {result.exact.length > 0 && <details open><summary>Passages identiques entre articles</summary><PairList pairs={result.exact} exact /></details>}
    {result.articles_with_passages >= 2 && <details open>
      <summary>Rapprochements et relation proposée</summary>
      <p>{claims.selection === 'minilm' ? 'MiniLM rapproche les passages qui se ressemblent.' :
        'Les passages sont rapprochés à partir des mots qu’ils ont en commun.'}
        {' '}Qwen propose une interprétation du lien entre les passages retenus.</p>
      {claims.status !== 'ok' && <p>{statuses[claims.status] || claims.status}</p>}
      {claims.status === 'ok' && !claims.items?.length && <p>Aucun rapprochement retenu entre les extraits examinés.</p>}
      <PairList pairs={claims.items || []} />
    </details>}
  </section>;
}
