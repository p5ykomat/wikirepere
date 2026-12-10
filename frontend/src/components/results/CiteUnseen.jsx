import React from 'react';

const percentage = new Intl.NumberFormat('fr', { style: 'percent', maximumFractionDigits: 1 });

export default function CiteUnseen({ pages }) {
  return (
    <section aria-labelledby="cite-unseen-title">
      <h3 id="cite-unseen-title">Références et Cite Unseen</h3>
      <p>Cette liste reflète les décisions de la communauté de Wikipédia en anglais.</p>
      {pages.map(page => {
        const analysis = page.cite_unseen;
        const key = page.unique_key || page.original_input || page.title;
        if (analysis?.status !== 'ok') {
          return <p key={key}><strong>{page.title}</strong> · Données indisponibles</p>;
        }
        const wiki = `https://${page.language}.wikipedia.org/w/index.php?oldid=${analysis.article_revision}`;
        const source = `https://meta.wikimedia.org/w/index.php?oldid=${analysis.source_revision}#enRspBlacklisted`;
        const date = new Date(analysis.source_fetched_at * 1000).toLocaleDateString('fr-FR', { timeZone: 'UTC' });

        return (
          <div key={key}>
            {pages.length > 1 && <h4>{page.title}</h4>}
            {analysis.share === null ? (
              <p>Aucune référence avec une URL exploitable.</p>
            ) : (
              <p>
                {analysis.matching_references} sur {analysis.references_with_url} références avec URL
                {' '}({percentage.format(analysis.share)}) · {analysis.matching_domains.length} {analysis.matching_domains.length === 1 ? 'domaine distinct' : 'domaines distincts'}
              </p>
            )}
            <p>
              <a href={wiki}>Révision de l’article</a> · <a href={source}>Liste Cite Unseen</a>
              {' '}récupérée le {date}{analysis.source_stale ? ' (dernière version disponible)' : ''}
            </p>
            {analysis.references.length > 0 && (
              <details>
                <summary>Voir les références concernées</summary>
                <ul>
                  {analysis.references.map(reference => (
                    <li key={reference.id}>
                      <a href={`${wiki}#${encodeURIComponent(reference.id)}`}>Voir dans l’article</a>
                      {' · '}{reference.urls.join(' · ')}
                    </li>
                  ))}
                </ul>
              </details>
            )}
          </div>
        );
      })}
    </section>
  );
}
