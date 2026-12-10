import React, { useState } from 'react';

const countNotes = entries => new Set(entries.map(entry => entry.note)).size;
const flaggedNotes = section => [...section.blocked, ...(section.cite_unseen || [])];
const hasFact = section => flaggedNotes(section).length ||
  section.requests.length || section.reverted_additions;
const when = item => item.date.replace('T', ' ').replace('Z', ' UTC');

function Cell({ value, status, denominator, neutral = false }) {
  const unknown = denominator === 0 || status === 'unavailable' || status === 'not_applicable';
  const label = denominator === 0 ? 'Sans URL' : status === 'not_applicable' ? 'Hors périmètre' : 'Indisponible';
  const level = unknown ? 'unknown' : neutral ? 'neutral' : denominator != null && value ? 'some' :
    value >= 3 ? 'high' : value ? 'some' : 'none';
  return <td className={'wr-attention-cell wr-attention-' + level}>
    {unknown ? label : <>
      <strong>{denominator == null ? value : percent.format(value / denominator)}</strong>
      {denominator != null && <small className="wr-coverage">{value} sur {denominator} notes avec lien</small>}
    </>}
  </td>;
}

function EvidenceList({ records, articleUrl }) {
  return <ul>{records.map((item, index) => <li key={index}>
    <strong>{item.domain}</strong>{' · '}
    <a href={item.source}>{item.name || item.list}</a>
    {item.note && <> · <a href={articleUrl + '#' + encodeURIComponent(item.note)}>Note de l’article</a></>}
  </li>)}</ul>;
}

function DiffList({ items }) {
  return <ul>{items.map(item => <li key={item.id}>
    <a href={item.diff}>Voir la modification du {when(item)}</a>
    {item.extract && <blockquote>{item.extract}</blockquote>}
    {item.urls.length > 0 && <p>Adresses ajoutées : {item.urls.join(' · ')}</p>}
    {(item.discussed.length > 0 || item.blocked.length > 0) &&
      <EvidenceList records={[...item.discussed, ...item.blocked]} />}
  </li>)}</ul>;
}

function DiscussionPanel({ discussion }) {
  if (!discussion || discussion.status === 'not_applicable') return null;
  return <details>
    <summary>Discussion de l’article</summary>
    {discussion.edits == null ? <p>Historique de discussion indisponible.</p> : <>
      <p>{discussion.edits} modifications de la page de discussion, dont {discussion.with_section} avec un titre de section dans le résumé. {discussion.status === 'partial' && 'Collecte partielle. ' }
        <a href={discussion.url}>Ouvrir la page de discussion</a>
      </p>
      <ul>{discussion.threads.map(thread => <li key={thread.title}>
        <a href={thread.diff}>{thread.title}</a> · {thread.edits} modifications associées
      </li>)}</ul>
    </>}
  </details>;
}

const percent = new Intl.NumberFormat('fr', { style: 'percent', maximumFractionDigits: 1 });

function AttentionOverview({ rhythm, discussion, facts, sections, date }) {
  if (!rhythm) return null;
  const { contributors, resumptions, rule } = rhythm;
  const ratio = contributors.registered_edits ? contributors.leading_edits / contributors.registered_edits : null;
  const decline = rhythm.resumptions_status === 'not_applicable' ? 'Période trop courte'
    : rhythm.resumptions_status === 'partial' ? 'Collecte partielle' : 'Aucune reprise repérée';
  return <>
    <dl className="wr-observations">
      <div>
        <dt>Sections avec un signal repéré</dt>
        <dd><strong>{facts}<span> / {sections}</span></strong>
          <small>Lien signalé par une liste, référence demandée ou ajout annulé repéré</small>
        </dd>
      </div>
      <div data-observed={resumptions.length > 0}>
        <dt>Reprises après une période calme</dt>
        <dd><strong>{resumptions.length || decline}</strong>
          <small>{rule.edits} modifications ou plus après {rule.quiet_days} jours d’affilée sans modification visible</small>
        </dd>
      </div>
      <div>
        <dt>Part des comptes les plus actifs</dt>
        <dd><strong>{ratio === null ? 'Indisponible' : percent.format(ratio)}</strong>
          {ratio !== null && <meter min={0} max={1} value={ratio} aria-label="Part des modifications des comptes enregistrés les plus actifs" />}
          <small>{contributors.leading_accounts} sur {contributors.accounts} comptes enregistrés observés · {contributors.leading_edits} sur {contributors.registered_edits} modifications
            {contributors.status === 'partial' && ' · collecte partielle'}</small>
        </dd>
      </div>
      <div>
        <dt>Modifications en discussion</dt>
        <dd><strong>{discussion?.edits ?? 'Indisponible'}</strong>
          {discussion?.edits != null && <small>{discussion.with_section} avec intitulé de fil{discussion.status === 'partial' && ' · collecte partielle'}</small>}
        </dd>
      </div>
    </dl>
    {resumptions.length > 0 && <details>
      <summary>Voir les reprises d’activité</summary>
      <ul>{resumptions.map(item => <li key={item.day}>{item.day} · {item.edits} modifications visibles après {item.quiet_days} jours calmes</li>)}</ul>
    </details>}
    {date && <p className="wr-coverage">Références relevées le {date.slice(0, 10)} (UTC). L’activité suit la période choisie.</p>}
  </>;
}

export default function AttentionPanel({ article, repeatedLinks, multiple }) {
  const [allSections, setAllSections] = useState(false);
  const attention = article.attention;
  if (!attention) return null;
  if (attention.status !== 'ok') return <section className="wr-panel"><h3>Carte d’attention</h3>
    <p>Carte indisponible pour cette révision.</p><DiscussionPanel discussion={attention.discussion} />
  </section>;
  const { sections, diffs, block_lists: lists } = attention;
  const flaggedSections = sections.filter(hasFact);
  const shownSections = allSections || flaggedSections.length === 0 ? sections : flaggedSections;
  const listAvailable = lists.some(list => list.source);
  const citeAvailable = attention.cite_unseen_status === 'ok';
  const blockStatus = !listAvailable && !citeAvailable ? 'unavailable' :
    citeAvailable && lists.length > 0 && lists.every(list => list.status === 'ok') ? 'ok' : 'partial';
  const reverted = diffs.items.filter(item => item.kind === 'reverted');
  const recent = diffs.items.filter(item => item.kind === 'recent');
  const mappedDiffs = reverted.filter(item => item.section !== null && item.extract);
  const links = repeatedLinks.filter(group => group.articles.some(page =>
    page.title === article.title && page.wiki === article.language));
  const history = article.blocks.history;
  const withPastBlock = history?.editors_with_public_block || 0;
  const withCurrentBlock = article.blocks.currently_blocked_editors || 0;

  return <section className="wr-panel wr-attention" aria-label="Carte d’attention">
    <h3>Carte d’attention</h3>
    <p>Repérez les sections à examiner, puis ouvrez les références, les modifications et les échanges associés.</p>
    <AttentionOverview rhythm={attention.rhythm} discussion={attention.discussion} date={article.collected_at}
      sections={sections.length} facts={flaggedSections.length} />
    <p className="wr-coverage">Les pourcentages portent sur les notes de la section qui contiennent un lien. Chaque note compte une fois par colonne.</p>
    {flaggedSections.length > 0 && flaggedSections.length < sections.length && (
      <div className="wr-section-filter">
        <p>{shownSections.length} sections affichées sur {sections.length}</p>
        <button type="button" aria-pressed={allSections} onClick={() => setAllSections(current => !current)}>
          Toutes les sections
        </button>
      </div>
    )}
    <div className="wr-table-wrap" role="region" aria-label="Mesures par section" tabIndex={0}>
      <table>
        <thead><tr><th scope="col">Section</th>
          <th scope="col">Notes avec un lien signalé<small className="wr-coverage">Listes de blocage ou Cite Unseen (Wikipédia en anglais){blockStatus === 'partial' && ' · Couverture partielle'}</small></th>
          <th scope="col">Notes citant un site de l’Observatoire<small className="wr-coverage">Voir l’avis de la communauté dans les preuves</small></th><th scope="col">Références demandées</th>
          <th scope="col">Ajouts annulés repérés{diffs.status === 'partial' && <small className="wr-coverage">Couverture partielle</small>}</th></tr></thead>
        <tbody>{shownSections.map(section => <tr key={section.anchor}>
          <th scope="row"><a href={attention.article_url + (section.anchor ? '#' + encodeURIComponent(section.anchor) : '')}>{section.title}</a></th>
          <Cell value={countNotes(flaggedNotes(section))} denominator={section.notes_with_urls} status={blockStatus} />
          <Cell value={countNotes(section.discussed)} denominator={section.notes_with_urls} status={attention.discussion_status} neutral />
          <Cell value={section.requests.length} status={attention.requests_status} />
          <Cell value={section.reverted_additions} status={diffs.status} />
        </tr>)}</tbody>
      </table>
    </div>

    <details>
      <summary>Voir les points d’attention et leurs preuves</summary>
      {(withPastBlock > 0 || withCurrentBlock > 0) && <div className="wr-attention-callout">
        <h4>Blocages publics locaux</h4>
        {withCurrentBlock > 0 && <p>{withCurrentBlock} sur {article.blocks.registered_editors} comptes enregistrés actifs sont bloqués au moment du relevé.</p>}
        {withPastBlock > 0 && <p>{withPastBlock} sur {history.covered_editors} comptes vérifiés ont un événement de blocage jusqu’à la fin de la période. Le journal renseigne sur les comptes et leur blocage, tandis que les diffs documentent les modifications.</p>}
      </div>}
      {sections.filter(section => section.discussed.length || flaggedNotes(section).length || section.requests.length)
        .map(section => <div key={section.anchor}>
          <h4>{section.title}</h4>
          {flaggedNotes(section).length > 0 && <><p>Liens signalés par une liste</p>
            <EvidenceList records={flaggedNotes(section)} articleUrl={attention.article_url} /></>}
          {section.discussed.length > 0 && <><p>Avis de l’Observatoire des sources</p>
            <EvidenceList records={section.discussed} articleUrl={attention.article_url} /></>}
          {section.requests.length > 0 && <ul>{section.requests.map((request, index) =>
            <li key={index}>Référence demandée : {request}</li>)}</ul>}
        </div>)}
      <h4>Ajouts annulés et modifications récentes</h4>
      <p>{reverted.length} diffs d’annulation lus sur {diffs.observed_reverted} modifications marquées comme annulées observées. {mappedDiffs.length} ajouts rattachés à une section et {attention.unassigned_reverted_additions} sans section établie.</p>
      {reverted.length > 0 && <DiffList items={reverted} />}
      {diffs.attempted_recent > 0 && <>
        <p>{recent.length} sur {diffs.attempted_recent} diffs récents lus. État de patrouille non vérifié.</p>
        <DiffList items={recent} />
      </>}
      {lists.length > 0 && <details>
        <summary>Couverture des listes et règles</summary>
        <ul>{lists.map(list => <li key={list.label}>
          {list.source ? <a href={list.source}>{list.label}</a> : list.label}
          {list.status === 'unavailable' && ' · indisponible'}
          {list.skipped > 0 && ' · ' + list.skipped + ' règles complexes hors du périmètre'}
        </li>)}</ul>
        <p>Correspondances avec les listes au moment du relevé. Les exceptions locales et la date d’entrée en vigueur d’une règle demandent une vérification séparée.</p>
      </details>}
    </details>

    {multiple && <details>
      <summary>Mêmes adresses ajoutées dans les articles analysés</summary>
      {links.length > 0 ? <ul>{links.map(group => <li key={group.kind + group.url}>
        <strong>{group.url}</strong> · {group.kind === 'reverted' ? 'Ajouts annulés' : 'Modifications récentes'}
        <ul>{group.articles.map(page => <li key={page.wiki + page.title}>
          {page.title} ({page.wiki}) · {page.diffs.map(item => <React.Fragment key={item.diff}><a href={item.diff}>{when(item)}</a>{' '}</React.Fragment>)}
        </li>)}</ul>
      </li>)}</ul> : <p>Aucune adresse identique dans les modifications examinées de cet article et des autres articles analysés.</p>}
    </details>}
    {attention.current_mentions?.length > 0 && <details>
      <summary>Où retrouver certains liens sur Wikipédia ?</summary>
      <p>Recherche de quelques adresses repérées dans les notes ou les ajouts examinés. Les résultats proviennent de l’index actuel des liens, à la date du relevé.</p>
      <ul>{attention.current_mentions.map(item => <li key={item.url}>
        <strong>{item.url}</strong>
        {item.status === 'unavailable' ? <p>Recherche indisponible.</p> :
          item.pages.length > 0 ? <ul>{item.pages.map(page => <li key={page.url}><a href={page.url}>{page.title}</a></li>)}</ul> : <p>Aucun autre article retrouvé dans cette recherche.</p>}
        {item.status === 'partial' && <p>Recherche partielle.</p>}
      </li>)}</ul>
    </details>}
    <DiscussionPanel discussion={attention.discussion} />
  </section>;
}
