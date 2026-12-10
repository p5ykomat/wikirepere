import React, { useRef, useState } from 'react';
import ConfigurationPage from './components/ConfigurationPage';
import ResultsPage from './components/ResultsPage';
import MethodPage from './components/results/MethodPage';
import Layout from './components/Layout';

const initialState = { status: 'idle', results: null, error: null, progress: 0 };

export default function App() {
  const [analysis, setAnalysis] = useState(initialState);
  const resultsRef = useRef(null);
  const setupRef = useRef(null);

  function startAnalysis() {
    setAnalysis({ ...initialState, status: 'loading' });
    requestAnimationFrame(() => resultsRef.current?.scrollIntoView({ block: 'start' }));
  }

  if (window.location.pathname.replace(/\/$/, '') === '/methode') {
    return <Layout><MethodPage /></Layout>;
  }

  return (
    <Layout>
      <div className="wr-workbench" ref={setupRef}>
        <section className="wr-intro" aria-labelledby="wr-home-title">
          <h1 id="wr-home-title">Explorer l’activité d’un article Wikipédia</h1>
          <p>Suivez ses modifications et ses consultations, examinez ses références et comparez ses chiffres à un corpus thématique.</p>
          <dl className="wr-intro-index">
            <div><dt>Chronologie</dt><dd>Consultations, modifications et annulations jour par jour.</dd></div>
            <div><dt>Références</dt><dd>Sources citées et correspondances avec Cite Unseen.</dd></div>
            <div><dt>Comparaison</dt><dd>Médianes et percentiles par thème.</dd></div>
          </dl>
        </section>

        <ConfigurationPage
          isAnalyzing={analysis.status === 'loading'}
          onAnalysisStart={startAnalysis}
          onAnalysisComplete={results => setAnalysis({ ...initialState, status: 'completed', results, progress: 100 })}
          onAnalysisError={error => setAnalysis({ ...initialState, status: 'error', error })}
          onProgressUpdate={progress => setAnalysis(previous => ({ ...previous, progress }))}
        />
      </div>
      <div ref={resultsRef} className="wr-results-anchor">
        <ResultsPage
          analysisState={analysis}
          onNewAnalysis={() => setupRef.current?.scrollIntoView({ block: 'start' })}
          onReset={() => setAnalysis(initialState)}
        />
      </div>
    </Layout>
  );
}
