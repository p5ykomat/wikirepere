import EditorialPanel, { AnalysisStages } from './results/EditorialPanel';
import AttentionPanel from './results/AttentionPanel';
import React, { useState } from 'react';
import { CartesianGrid, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts';
import CiteUnseen from './results/CiteUnseen';
import topicLabels from './results/topicLabels.fr.json';
import { API_BASE } from '../services/api';
import { downloadReport } from './results/reportExport';
import './results/wikiRepereResults.css';

const number = new Intl.NumberFormat('fr-FR', { maximumFractionDigits: 1 });
const percent = new Intl.NumberFormat('fr-FR', { style: 'percent', maximumFractionDigits: 1 });
const dates = new Intl.DateTimeFormat('fr-FR', { dateStyle: 'medium', timeZone: 'UTC' });
const dayLabel = day => dates.format(new Date(day + 'T00:00:00Z'));

const metricLabels = {
  views: 'Consultations', edits: 'Modifications visibles',
  reverted_edit_share: 'Modifications marquées comme annulées',
  top_registered_share: 'Part du compte enregistré le plus actif',
};
const seriesLabels = {
  views: 'Consultations', edits: 'Modifications',
  edits_tagged_reverted: 'Modifications marquées comme annulées',
  revert_actions: 'Actions d’annulation',
};
const displayTopic = topic => {
  const name = topic.split('.').at(-1).replaceAll('*', '').replaceAll(' ', '_').toLowerCase();
  return topicLabels[name] || name.replaceAll('_', ' ');
};
const protectionLabels = {
  protect: 'Protection appliquée', unprotect: 'Protection levée',
  modify: 'Protection modifiée', move_prot: 'Protection déplacée',
};
const format = (key, value) => (key.endsWith('_share') ? percent : number).format(value);

function MetricValue({ name, result }) {
  if (!result || result.value == null) {
    return <span>{result?.status === 'not_applicable' ? 'Sans objet' : 'Indisponible'}</span>;
  }
  return <>{format(name, result.value)}{result.status === 'partial' && <small> · Collecte partielle</small>}</>;
}

function Timeline({ article }) {
  const [series, setSeries] = useState('edits');
  const data = article.timeline;
  return (
    <section className="wr-panel" aria-label="Chronologie éditoriale">
      <div className="wr-panel-header">
        <h3>Chronologie éditoriale</h3>
        <div className="wr-field">
          <label htmlFor="wr-timeline-series">Afficher</label>
          <select id="wr-timeline-series" value={series} onChange={event => setSeries(event.target.value)}>
            {Object.entries(seriesLabels).map(([key, label]) => <option value={key} key={key}>{label}</option>)}
          </select>
        </div>
      </div>
      {data.some(row => row[series] != null) ? (
        <div className="wr-chart">
          <ResponsiveContainer width="100%" height={248}>
            <LineChart data={data} margin={{ left: 0, right: 12, top: 10, bottom: 4 }}>
              <CartesianGrid vertical={false} stroke="var(--wr-border)" />
              <XAxis dataKey="day" minTickGap={24} tickFormatter={dayLabel} tick={{ fontSize: 11 }} />
              <YAxis allowDecimals={false} width={48} tick={{ fontSize: 11 }} />
              <Tooltip labelFormatter={dayLabel} formatter={value => [number.format(value), seriesLabels[series]]} />
              <Line dataKey={series} stroke="var(--wr-accent)" strokeWidth={2} dot={data.length === 1}
                connectNulls={false} isAnimationActive={false} />
            </LineChart>
          </ResponsiveContainer>
        </div>
      ) : <p>Aucune donnée disponible pour cette série.</p>}
      {series === 'revert_actions' && <p>Une action d’annulation est une modification qui défait une modification précédente. Les exemples sont accessibles jour par jour ci-dessous.</p>}
      <details>
        <summary>Voir les valeurs jour par jour</summary>
        <div className="wr-table-wrap">
          <table>
            <thead><tr><th scope="col">Date UTC</th>{Object.values(seriesLabels).map(label => <th key={label} scope="col">{label}</th>)}</tr></thead>
            <tbody>{data.map(row => <tr key={row.day}>
              <th scope="row">{dayLabel(row.day)}</th>
              {Object.keys(seriesLabels).map(key => <td key={key}>
                {row[key] == null ? 'Indisponible' : number.format(row[key])}
                {key === 'revert_actions' && row.revert_examples?.length > 0 && <ul>
                  {row.revert_examples.map((id, i) => <li key={id}><a href={`https://${article.language}.wikipedia.org/w/index.php?diff=${id}`}
                    aria-label={`Voir l’annulation ${i + 1} du ${dayLabel(row.day)}`}>Voir l’annulation {i + 1}</a></li>)}
                </ul>}
              </td>)}
            </tr>)}</tbody>
          </table>
        </div>
      </details>
      <details>
        <summary>Voir les événements de protection</summary>
        <p>Protection actuelle de l’édition de la page : {article.protection.current.map(item => item.level).join(', ') || 'aucune protection locale affichée'}.</p>
        {article.protection.events_status !== 'ok' && <p>Journal partiel ou indisponible.</p>}
        {article.protection.events.length > 0
          ? <ul>{article.protection.events.map(event => <li key={event.id}>{dayLabel(event.date)} · {protectionLabels[event.action]}</li>)}</ul>
          : article.protection.events_status === 'ok' && <p>Aucun événement public pour le titre analysé sur cette période.</p>}
      </details>
    </section>
  );
}

function TopicPanel({ article, onCorpusPeriod }) {
  const { topics, comparison } = article;
  const [corpus, setCorpus] = useState(() => (comparison.groups.find(group => group.suggested) || comparison.groups.find(group => group.size))?.key || '');
  const group = comparison.groups.find(item => item.key === corpus);
  const differentDates = group && Object.values(group.metrics).some(item => item.status === 'incompatible_period');
  return (
    <section className="wr-panel">
      <h3>Thématiques et corpus de référence</h3>
      <p>Le modèle de Wikimédia classe le sujet de l’article à partir de ses liens internes.</p>
      {topics.items.length
        ? <ul className="wr-topics">{topics.items.map(item => (
          <li key={item.topic}>{displayTopic(item.topic)}
            {' · '}{percent.format(item.score)}</li>
        ))}</ul>
        : <p>{topics.status === 'unavailable' ? 'Classification indisponible.' : 'Aucune thématique proposée pour cet article.'}</p>}
      <div className="wr-field">
        <label htmlFor="wr-corpus-select">Comparer à un corpus</label>
        <select id="wr-corpus-select" value={corpus} onChange={event => setCorpus(event.target.value)}>
          <option value="">Choisir un corpus</option>
          {comparison.groups.map(item => <option key={item.key} value={item.key}>
            {item.label}{item.size ? ` · ${item.size} articles` : ''}
          </option>)}
        </select>
      </div>
      {differentDates && comparison.period && <div className="wr-attention-callout">
        <p>Le corpus a été mesuré du {dayLabel(comparison.period.start)} au {dayLabel(comparison.period.end)}. Relancez l’analyse sur ces dates pour comparer les mêmes jours.</p>
        <button type="button" onClick={() => onCorpusPeriod(comparison.period)}>Relancer sur les dates du corpus</button>
      </div>}
      {group?.size > 0 && <details>
        <summary>Voir les données du corpus</summary>
        <a href={`${API_BASE}/api/corpora/${group.key}?format=csv`}>Télécharger les articles du corpus (CSV)</a>
      </details>}
      {group && !differentDates && (
        <div className="wr-table-wrap">
          <table>
            <thead><tr><th scope="col">Indicateur</th><th scope="col">Valeur médiane du corpus</th><th scope="col">Position dans le corpus</th><th scope="col">Articles avec une mesure</th></tr></thead>
            <tbody>{Object.entries(group.metrics).map(([key, item]) => <tr key={key}>
              <th scope="row">{metricLabels[key]}</th>
              <td>{item.status === 'ok' ? format(key, item.median) : 'Indisponible'}</td>
              <td>{item.status === 'ok' ? <div className="wr-percentile">
                <meter min="0" max="100" value={item.percentile} aria-label={`Percentile pour ${metricLabels[key]}`} />
                {percent.format(item.percentile / 100)}
              </div> : item.observations < comparison.min_observations ? `Minimum ${comparison.min_observations} articles` : 'Mesure indisponible pour cet article'}</td>
              <td>{number.format(item.observations)}{item.status === 'ok' && (
                <small className="wr-coverage">{item.scope === 'similar_length' ? 'Longueurs comparables' : 'Thème entier'}</small>
              )}</td>
            </tr>)}</tbody>
          </table>
        </div>
      )}
      {!comparison.period && <p>{article.language === 'fr' ? 'Le corpus de référence est indisponible.' :
        'Le corpus de référence couvre Wikipédia en français.'}</p>}
      <details>
        <summary>Comprendre la comparaison</summary>
        <p>Une position de 80 % signifie que la mesure est au-dessus d’environ 80 % des articles du corpus, en tenant compte des égalités. Le calcul exige au moins {comparison.min_observations} articles avec une mesure exploitable et privilégie ceux de longueur proche.</p>
        <a href="https://meta.wikimedia.org/wiki/Research:Language-Agnostic_Topic_Classification">Documentation du modèle Wikimédia</a>
      </details>
    </section>
  );
}

function ArticleReport({ article, onCorpusPeriod }) {
  return (
    <>
      <div className="wr-figures">
        {Object.entries(article.stats).map(([key, result]) => (
          <div className="wr-figure" key={key}>
            <span>{metricLabels[key]}</span>
            <strong><MetricValue name={key} result={result} /></strong>
            {key === 'views' && result.denominator > 0 && <small>{number.format(result.denominator)} jours couverts</small>}
            {key === 'top_registered_share' && result.denominator > 0 && <small>{number.format(result.denominator)} {result.denominator === 1 ? 'modification par un compte enregistré' : 'modifications par des comptes enregistrés'}</small>}
            {key === 'reverted_edit_share' && result.denominator > 0 && <small>{number.format(result.denominator)} {result.denominator === 1 ? 'modification avec balises accessibles' : 'modifications avec balises accessibles'}</small>}
          </div>
        ))}
      </div>
      <details className="wr-panel">
        <summary>Comprendre les indicateurs</summary>
        <p>Les consultations couvrent les jours disponibles pour le titre analysé. Les modifications comptent les révisions visibles de l’article. Le taux de modifications marquées comme annulées utilise les balises publiques de MediaWiki.</p>
        <p>La concentration divise les modifications du compte enregistré le plus actif par celles de l’ensemble des comptes enregistrés observés sur l’article.</p>
        <a href="https://www.mediawiki.org/wiki/Manual:Reverts">Documentation des annulations</a>
      </details>
      <Timeline article={article} />
      <details className="wr-panel">
        <summary>Détail de la liste Cite Unseen (Wikipédia en anglais)</summary>
        <CiteUnseen pages={[article]} />
      </details>
      <TopicPanel article={article} onCorpusPeriod={onCorpusPeriod} />
      <section className="wr-panel">
        <h3>Comptes et blocages publics</h3>
        {article.blocks.status === 'ok' && article.blocks.registered_editors > 0
          ? <p>Comptes actuellement bloqués localement : {number.format(article.blocks.currently_blocked_editors)} sur {number.format(article.blocks.registered_editors)} comptes enregistrés actifs sur l’article.</p>
          : <p>{article.blocks.status === 'ok' ? 'Aucun compte enregistré actif dans la période.' : 'Collecte partielle ou indisponible.'}</p>}
        {article.blocks.status === 'ok' && article.blocks.currently_blocked_editors > 0 && <p>
          {number.format(article.blocks.edits_by_currently_blocked)} modifications par ces comptes dans la période
          {' · '}{number.format(article.blocks.only_partial)} comptes avec blocage uniquement partiel
          {' · '}{number.format(article.blocks.indefinite)} comptes avec au moins un blocage indéfini
        </p>}
        {article.blocks.history?.status === 'ok' && article.blocks.history.registered_editors > 0 && (
          <p>Au {dayLabel(article.blocks.history.cutoff)}, {number.format(article.blocks.history.editors_with_public_block)} des {number.format(article.blocks.history.registered_editors)} comptes analysés avaient un blocage local dans le journal public.</p>
        )}
        {article.blocks.history?.status === 'partial' && (
          <p>Historique partiel : {number.format(article.blocks.history.covered_editors)} comptes sur {number.format(article.blocks.history.registered_editors)} vérifiés.</p>
        )}
        {article.blocks.history?.status === 'not_collected' && <p>Historique non collecté au-delà de 20 comptes pour cette analyse.</p>}
      </section>
    </>
  );
}

export default function ResultsPage({ analysisState, onNewAnalysis, onReset, onArticleSelect, onCorpusPeriod }) {
  const { status, results, error, progress, stages, selectedArticle = 0 } = analysisState;
  if (status === 'idle') return null;
  if (status === 'loading') return (
    <section className="wr-report" aria-busy="true" aria-labelledby="wr-loading-title">
      <div className="wr-panel wr-loading">
        <div className="wr-loading-ring" aria-hidden="true"><span>{stages || progress === 0 ? '•' : progress + '%'}</span></div>
        <div>
          <h2 id="wr-loading-title">Analyse en cours</h2>
          <p>WikiRepère collecte les révisions, les références et les discussions de chaque article.</p>
          <AnalysisStages progress={progress} stages={stages} />
        </div>
      </div>
    </section>
  );
  if (status === 'error') return (
    <section className="wr-report">
      <h2>Analyse interrompue</h2><p role="alert">{error}</p><button type="button" onClick={onReset}>Fermer</button>
    </section>
  );
  if (!results) return null;
  const index = Math.min(selectedArticle, Math.max(0, results.pages.length - 1));
  const article = results.pages[index];
  return (
    <section className="wr-report" aria-labelledby="wr-report-title">
      <header className="wr-report-header">
        <div>
          <h2 id="wr-report-title">Résultats de l’analyse</h2>
          <p>Du {dayLabel(results.period.start)} au {dayLabel(results.period.end)} · UTC</p>
        </div>
        <div className="wr-actions">
          <a className="wr-action-link" href="/methode">Comment ça marche ?</a>
          <button type="button" onClick={() => downloadReport(results, 'csv')}>Exporter en CSV</button>
          <button type="button" onClick={() => downloadReport(results, 'json')}>Exporter en JSON</button>
          <button type="button" onClick={onNewAnalysis}>Nouvelle analyse</button>
        </div>
      </header>
      {results.unavailable_pages.length > 0 && (
        <p role="status">Articles indisponibles pour cette analyse : {results.unavailable_pages.map(item => item.title).join(', ')}.</p>
      )}
      {results.pages.length > 1 && <EditorialPanel result={results.enrichments} pages={results.pages} />}
      {results.pages.length > 1 && <label>Article affiché
        <select value={index} onChange={event => onArticleSelect(Number(event.target.value))}>
          {results.pages.map((item, i) => <option key={i} value={i}>{item.title} ({item.language})</option>)}
        </select>
      </label>}
      {article && <>
        <h3 className="wr-article-title">{article.title}</h3>
        {article.article_url && <a href={article.article_url}>Ouvrir l’article sur Wikipédia</a>}
        {article.last_edit_at && <p>Dernière modification visible le {dayLabel(article.last_edit_at.slice(0, 10))} (UTC).</p>}
        {article.article_badges?.badges.length > 0 && <p>{article.article_badges.badges.map(badge => (
          <a key={badge} href={`https://www.wikidata.org/wiki/${badge}`}>
            {badge === 'Q17437796' ? 'Article de qualité' : 'Bon article'}
          </a>
        )).reduce((links, link, index) => index ? [...links, ' · ', link] : [link], [])}</p>}
        <AttentionPanel key={`attention:${article.language}:${article.page_id}`} article={article} repeatedLinks={results.repeated_links || []} multiple={results.pages.length > 1} />
        <EditorialPanel result={results.enrichments} article={article} />
        <ArticleReport article={article} onCorpusPeriod={onCorpusPeriod} key={`${article.language}:${article.page_id}`} />
      </>}
    </section>
  );
}
