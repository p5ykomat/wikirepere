import React from 'react';
import '../styles/wikiRepere.css';

export default function Layout({ children }) {
  return (
    <div className="wr-site">
      <a className="wr-skip" href="#contenu">Aller au contenu</a>
      <header className="wr-site-header">
        <div className="wr-site-nav">
          <a className="wr-wordmark" href="/">WikiRepère</a>
          <nav aria-label="Navigation principale">
            <a href="/decouvrir">Découvrir des passages</a>
            <a href="/methode">Comment ça marche ?</a>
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
