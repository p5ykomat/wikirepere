import React from 'react';
import { ArrowRightIcon } from '@heroicons/react/24/solid';
import '../styles/wikimetron.css';

const WIKI_BAROMETER_URL = 'https://wikisensibarometer.disinfo-prompt.eu/';

const Layout = ({ children, pageTitle, subtitle, onBackToConfig }) => (
  <div className="wikimetron-app">
    <header className="wikimetron-header minimal-header">
      <div className="minimal-container">
        <div className="header-content-principal">
          <a
            href="https://disinfo-prompt.eu/"
            target="_blank"
            rel="noopener noreferrer"
            className="header-logo-link"
          >
            <img
              src="/prompt.png"
              alt="Projet PROMPT"
              className="header-logo"
            />
          </a>
          <h1 className="minimal-title">WikiRepère</h1>
          <a className="barometer-link barometer-link-header" href="/methode">Comment ça marche ?</a>
          <a
            href={WIKI_BAROMETER_URL}
            target="_blank"
            rel="noopener noreferrer"
            className="barometer-link barometer-link-header"
            aria-label="Open Wiki Barometer in a new tab"
          >
            <span className="barometer-link-text">Wiki Barometer</span>
            <ArrowRightIcon className="barometer-link-icon" aria-hidden="true" />
          </a>
        </div>
      </div>
    </header>
    <main className="main-content">
      {children}
    </main>
    <footer className="wikimetron-footer">
      <div className="footer-content">
        <a
          href={WIKI_BAROMETER_URL}
          target="_blank"
          rel="noopener noreferrer"
          className="barometer-link barometer-link-footer"
          aria-label="Open Wiki Barometer in a new tab"
        >
          <span className="barometer-link-text">Wiki Barometer</span>
          <ArrowRightIcon className="barometer-link-icon" aria-hidden="true" />
        </a>
        <div className="footer-logos">
          <a
            href="https://www.opsci.ai"
            target="_blank"
            rel="noopener noreferrer"
            className="footer-logo-link"
          >
            <img
              src="/opsci-logo-hw.png"
              alt="Projet PROMPT"
              className="footer-logo"
            />
          </a>
          <a
            href="https://www.wikimedia.fr/"
            target="_blank"
            rel="noopener noreferrer"
            className="footer-logo-link"
          >
            <img
              src="/Wikimedia_France_logo_-_horizontal_-_white.svg.png"
              alt="Wikimédia France"
              className="footer-logo footer-logo-2"
            />
          </a>
        </div>
        <p>
          WikiRepère est un fork de Wikimetron 2.0. Le projet PROMPT à l’origine du code a reçu un financement de la Commission européenne (CNECT/LC-02629302).
        </p>
        <div className="footer-eu">
          <img
            src="/cofunded_by_eu.png"
            alt="Co-funded by the European Union"
            className="eu-logo"
          />
        </div>
      </div>
    </footer>
  </div>
);

export default Layout;
