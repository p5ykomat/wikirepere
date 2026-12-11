import React from 'react';
import '../styles/wikiRepere.css';

export default function Layout({ children }) {
  return (
    <div className="wr-site">
      <a className="wr-skip" href="#contenu">Aller au contenu</a>
      <header className="wr-site-header">
        <div className="wr-site-nav">
          <a className="wr-wordmark" href="/"><span className="wr-brand-mark" aria-hidden="true" />WikiRepère</a>
          <nav aria-label="Navigation principale">
            <a href="/analyser">Analyser un article</a>
            <a href="/liens">Scanner les liens</a>
            <a href="/direct">Observer en direct</a>
          </nav>
        </div>
      </header>
      <main id="contenu" className="wr-site-main">{children}</main>
      <footer className="wr-site-footer">
        <a href="/methode#depuis-wikimetron">Origine du projet et licence</a>
      </footer>
    </div>
  );
}
