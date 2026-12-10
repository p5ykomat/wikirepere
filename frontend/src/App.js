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
          <p>Repérez les sections qui méritent un examen et remontez aux références, aux modifications et aux discussions qui l’expliquent.</p>
          <dl className="wr-intro-index">
            <div><dt>Carte d’attention</dt><dd>Sources discutées, références demandées et ajouts annulés par section.</dd></div>
            <div><dt>Activité éditoriale</dt><dd>Reprises après une période calme, concentration des modifications et discussions.</dd></div>
            <div><dt>Entre articles</dt><dd>Retrouvez les passages répétés et ouvrez les échanges qui les éclairent.</dd></div>
          </dl>
        </section>

        <ConfigurationPage
          isAnalyzing={analysis.status === 'loading'}
          onAnalysisStart={startAnalysis}
          onAnalysisComplete={results => setAnalysis({ ...initialState, status: 'completed', results, progress: 100 })}
          onAnalysisError={error => setAnalysis({ ...initialState, status: 'error', error })}
          onProgressUpdate={(progress, stages) => setAnalysis(previous => ({ ...previous, progress, stages }))}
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
