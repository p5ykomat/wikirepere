import React from 'react';
import './wikiRepereResults.css';

export default function MethodPage() {
  return (
    <article className="wr-report" aria-labelledby="method-title">
      <header className="wr-report-header">
        <div>
          <h2 id="method-title">Comment ça marche ?</h2>
          <p>Les données, les calculs et les limites de WikiRepère.</p>
        </div>
        <a href="/">Revenir à l’analyse</a>
      </header>

      <section className="wr-panel">
        <h3>Analyser un article</h3>
        <ol>
          <li>Indiquez le titre ou l’URL d’un article Wikipédia.</li>
          <li>Choisissez une période, en dates UTC. Le bouton « Utiliser la période des corpus » permet de lancer une comparaison.</li>
          <li>Lisez les chiffres principaux, puis ouvrez le détail de la chronologie, des références ou des blocages.</li>
          <li>Téléchargez le rapport en CSV ou JSON pour conserver les résultats et les données de référence.</li>
        </ol>
      </section>

      <section className="wr-panel">
        <h3>Lire les indicateurs</h3>
        <dl>
          <dt>Consultations et modifications</dt>
          <dd>Les consultations viennent de Pageviews. Les modifications correspondent aux révisions visibles dans MediaWiki. Une journée sans donnée reste indisponible.</dd>
          <dt>Annulations</dt>
          <dd>Le taux utilise la balise MediaWiki des modifications marquées comme annulées parmi les révisions dont les balises sont accessibles. Les actions d’annulation apparaissent dans une série distincte.</dd>
          <dt>Références</dt>
          <dd>WikiRepère calcule la part des notes avec une URL exploitable qui contiennent une adresse correspondant à la section « enRspBlacklisted » de Cite Unseen. La classification reflète le consensus de Wikipédia en anglais.</dd>
          <dt>Blocages publics</dt>
          <dd>Le rapport présente des agrégats de comptes ayant modifié l’article sur la période. Le statut actuel et les événements du journal local sont relevés séparément. La couverture de l’historique est indiquée quand elle est partielle.</dd>
        </dl>
      </section>

      <section className="wr-panel">
        <h3>Comparer à un corpus thématique</h3>
        <p>Le modèle de Wikimédia propose des thèmes à partir des liens internes de l’article. Sélectionnez un corpus pour voir la médiane, l’effectif valide et le percentile de l’article sur la même période. La comparaison privilégie des longueurs proches lorsque le corpus offre assez d’observations.</p>
        <p>Le percentile situe une mesure dans un échantillon de référence. L’interprétation du sujet, des sources et des échanges éditoriaux reste à faire à partir de l’article et de son historique.</p>
        <a href="https://meta.wikimedia.org/wiki/Research:Language-Agnostic_Topic_Classification">Documentation du modèle Wikimédia</a>
      </section>

      <section className="wr-panel">
        <h3>Les données et l’hébergement</h3>
        <p>WikiRepère utilise les API de Wikimédia et exécute ses analyses sur Toolforge. Cet environnement permet aussi d’évaluer les références structurées de Wikimédia Enterprise sans jeton. Les résultats actuels s’appuient sur MediaWiki pour les références.</p>
      </section>

      <section className="wr-panel" id="depuis-wikimetron">
        <h3>Ce qui change depuis Wikimétron</h3>
        <p>WikiRepère est un fork de Wikimétron 2.0. Le dépôt conserve l’historique, les crédits du code d’origine et la licence GNU AGPL v3 ou ultérieure.</p>
        <ul>
          <li><strong>Collecte fiabilisée.</strong> L’historique de révisions est partagé entre les calculs. Le rapport distingue un zéro mesuré, une collecte partielle et une donnée indisponible.</li>
          <li><strong>Cite Unseen corrigé.</strong> Le fichier de domaines d’origine a été remplacé par une section précise et versionnée. Le calcul porte sur les notes avec URL.</li>
          <li><strong>Indicateurs remplacés.</strong> Le rapport présente des annulations observées et des blocages publics agrégés. Le score global, le bonus par statut de contributeur et la liste statique de faux-nez ont été retirés du parcours.</li>
          <li><strong>Nouveaux usages.</strong> Chronologie quotidienne, comparaison par thème, téléchargement du corpus et exports CSV et JSON.</li>
        </ul>
        <p><a href="https://github.com/opinionscience/wikimetron2.0">Dépôt original de Wikimétron 2.0</a></p>
        <p><a href="https://gitlab.wikimedia.org/toolforge-repos/wikirepere">Code de WikiRepère sur GitLab Wikimédia</a></p>
      </section>
    </article>
  );
}
