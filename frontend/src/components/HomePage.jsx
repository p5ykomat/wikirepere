import React from 'react';

export default function HomePage() {
  return <section className="wr-portal" aria-labelledby="wr-portal-title">
    <header>
      <h1 id="wr-portal-title">Que voulez-vous faire ?</h1>
      <p>Explorez les modifications, les sources et les échanges sur Wikipédia.</p>
    </header>
    <div className="wr-paths">
      <a className="wr-path wr-path-article" href="/analyser">
        <span className="wr-path-figure wr-path-figure-article" aria-hidden="true"><i /><i /><i /></span>
        <h2>Analyser un article</h2>
        <p>Retrouvez les passages qui changent, les références qui les étayent et les affirmations qui circulent entre articles.</p>
        <span className="wr-path-action">Ouvrir l’analyse <span aria-hidden="true">↗</span></span>
      </a>
      <a className="wr-path wr-path-live" href="/direct">
        <span className="wr-path-figure wr-path-figure-live" aria-hidden="true"><i /><i /><i /></span>
        <h2>Observer Wikipédia en direct</h2>
        <p>Suivez les modifications et les créations sur Wikipédia en français, puis ouvrez les diffs où plusieurs signaux se rencontrent.</p>
        <span className="wr-path-action">Ouvrir le flux <span aria-hidden="true">↗</span> <small>Bêta</small></span>
      </a>
    </div>
    <p><a href="/liens">Scanner uniquement les liens d’un article</a></p>
  </section>;
}
