import React, { useEffect, useRef, useState } from 'react';
import ConfigurationPage from './components/ConfigurationPage';
import DiscoveryPage from './components/DiscoveryPage';
import HomePage from './components/HomePage';
import LivePage, { LiveMethod } from './components/LivePage';
import LinkScannerPage from './components/LinkScannerPage';
import ResultsPage from './components/ResultsPage';
import MethodPage from './components/results/MethodPage';
import Layout from './components/Layout';

const initialState = { status: 'idle', results: null, error: null, progress: 0, selectedArticle: 0 };
const reportStorageKey = 'wikirepere:report:v1';
const scrollStorageKey = 'wikirepere:report-scroll:v1';

function restoreAnalysis() {
  try {
    const saved = JSON.parse(window.sessionStorage.getItem(reportStorageKey));
    if (Array.isArray(saved?.results?.pages) && Array.isArray(saved.results.unavailable_pages) && saved.results.period) {
      return {
        ...initialState,
        status: 'completed',
        progress: 100,
        results: saved.results,
        selectedArticle: Number.isInteger(saved.selectedArticle) && saved.selectedArticle >= 0 ? saved.selectedArticle : 0,
      };
    }
  } catch {
    // The report remains usable when session storage is disabled.
  }
  return initialState;
}

export default function App() {
  const route = window.location.pathname.replace(/\/$/, '');
  const isAnalysis = route === '/analyser' || (!route && window.location.hash === '#resultats');
  const [analysis, setAnalysis] = useState(() => isAnalysis ? restoreAnalysis() : initialState);
  const resultsRef = useRef(null);
  const setupRef = useRef(null);
  const runAnalysisRef = useRef(null);

  useEffect(() => {
    if (!isAnalysis) return;
    try {
      if (analysis.status === 'completed') {
        window.sessionStorage.setItem(reportStorageKey, JSON.stringify({
          results: analysis.results,
          selectedArticle: analysis.selectedArticle,
        }));
      } else {
        window.sessionStorage.removeItem(reportStorageKey);
      }
    } catch {
      // The report is still available in memory.
    }
  }, [analysis.status, analysis.results, analysis.selectedArticle, isAnalysis]);

  useEffect(() => {
    if (analysis.status !== 'completed') return;
    function saveScroll() {
      try {
        window.sessionStorage.setItem(scrollStorageKey, String(window.scrollY));
      } catch {
        // Browser scrolling still works when storage is disabled.
      }
    }

    const navigationType = window.performance.getEntriesByType('navigation')[0]?.type;
    const frame = requestAnimationFrame(() => {
      if (navigationType === 'back_forward') {
        try {
          const value = window.sessionStorage.getItem(scrollStorageKey);
          if (value !== null && Number.isFinite(Number(value))) {
            window.scrollTo({ top: Number(value), behavior: 'instant' });
            return;
          }
        } catch {
          // Use the report anchor when available.
        }
      }
      if (window.location.hash === '#resultats') resultsRef.current?.scrollIntoView({ block: 'start' });
    });
    window.addEventListener('pagehide', saveScroll);
    return () => {
      cancelAnimationFrame(frame);
      window.removeEventListener('pagehide', saveScroll);
    };
  }, [analysis.status]);

  function startAnalysis() {
    setAnalysis({ ...initialState, status: 'loading' });
    requestAnimationFrame(() => resultsRef.current?.scrollIntoView({ block: 'start' }));
  }

  if (route === '/methode') {
    return <Layout><MethodPage /></Layout>;
  }
  if (route === '/decouvrir') {
    return <Layout><DiscoveryPage /></Layout>;
  }
  if (route === '/liens') {
    return <Layout><LinkScannerPage /></Layout>;
  }
  if (route === '/direct' || route === '/direct/methode') {
    return <Layout>{route === '/direct' ? <LivePage /> : <LiveMethod />}</Layout>;
  }
  if (!isAnalysis) return <Layout><HomePage /></Layout>;

  return (
    <Layout>
      <div className="wr-workbench" ref={setupRef}>
        <section className="wr-intro" aria-labelledby="wr-home-title">
          <h1 id="wr-home-title">Explorer l’activité d’un article Wikipédia</h1>
          <p>Repérez les sections qui méritent un examen et remontez aux références, aux modifications et aux discussions qui l’expliquent.</p>
          <p><a href="/methode">Comment ça marche ?</a></p>
          <dl className="wr-intro-index">
            <div><dt>Carte d’attention</dt><dd>Sources discutées, références demandées et ajouts annulés par section.</dd></div>
            <div><dt>Activité éditoriale</dt><dd>Reprises après une période calme, concentration des modifications et discussions.</dd></div>
            <div><dt><a href="/decouvrir">Découvrir des passages récurrents</a></dt><dd>Explorez les annulations sur Wikipédia en français sans choisir d’article à l’avance.</dd></div>
          </dl>
        </section>

        <ConfigurationPage
          runAnalysisRef={runAnalysisRef}
          isAnalyzing={analysis.status === 'loading'}
          onAnalysisStart={startAnalysis}
          onAnalysisComplete={results => setAnalysis({ ...initialState, status: 'completed', results, progress: 100 })}
          onAnalysisError={error => setAnalysis({ ...initialState, status: 'error', error })}
          onProgressUpdate={(progress, stages) => setAnalysis(previous => ({ ...previous, progress, stages }))}
        />
      </div>
      <div id="resultats" ref={resultsRef} className="wr-results-anchor">
        <ResultsPage
          analysisState={analysis}
          onCorpusPeriod={period => runAnalysisRef.current(analysis.results.pages, period, Boolean(analysis.results.enrichments))}
          onArticleSelect={selectedArticle => setAnalysis(previous => ({ ...previous, selectedArticle }))}
          onNewAnalysis={() => setupRef.current?.scrollIntoView({ block: 'start' })}
          onReset={() => setAnalysis(initialState)}
        />
      </div>
    </Layout>
  );
}
