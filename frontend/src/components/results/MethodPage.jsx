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
          <li>Commencez par la carte d’attention. Ouvrez ensuite les résultats, la chronologie ou les références qui vous intéressent.</li>
          <li>Téléchargez le rapport en CSV ou JSON pour conserver les résultats et les données de référence.</li>
        </ol>
      </section>

      <section className="wr-panel">
        <h3>Lire la carte d’attention</h3>
        <dl>
          <dt>Sources discutées et liens soumis à une règle</dt>
          <dd>Sur Wikipédia en français, les notes avec URL sont rapprochées des domaines explicitement indiqués dans l’Observatoire des sources. Chaque correspondance ouvre la discussion ou la règle publique. Les listes de domaines actuelles et les règles anti-spam simples sont lues séparément. La couverture signale les règles complexes écartées.</dd>
          <dt>Références demandées</dt>
          <dd>WikiRepère relève les balises visibles « référence nécessaire » de la version de l’article au moment de la collecte. Une note réutilisée peut compter dans plusieurs sections.</dd>
          <dt>Rythme éditorial</dt>
          <dd>Une reprise est signalée à partir de trois modifications visibles le même jour UTC après au moins sept jours complets sans modification visible dans la période. Une journée inconnue interrompt la série. La part des comptes les plus actifs correspond aux modifications des trois premiers comptes enregistrés parmi les modifications attribuées à des comptes enregistrés.</dd>
          <dt>Modifications et échanges</dt>
          <dd>La carte examine jusqu’à 12 modifications visibles marquées comme annulées. Les preuves lient vers le diff public. Quand la période comprend aujourd’hui en UTC, elle ajoute jusqu’à 4 diffs récents dont l’état de patrouille reste inconnu. Les résumés publics de la page Discussion permettent de regrouper certains échanges par intitulé de fil.</dd>
          <dt>Liens récurrents</dt>
          <dd>Pour un article, le rapport peut chercher deux adresses dans les liens actuellement indexés sur cette Wikipédia. Si plusieurs articles sont analysés ensemble, il rapproche aussi les adresses identiques des ajouts examinés. L’intensité de la couleur indique un nombre par colonne. L’interprétation du contenu se fait à partir des preuves.</dd>
        </dl>
        <p>Les travaux sur le conflit éditorial et la coordination ont inspiré la lecture conjointe des annulations et des échanges.</p>
        <ul>
          <li><a href="https://doi.org/10.1371/journal.pone.0038869">Yasseri et al., Dynamics of Conflicts in Wikipedia</a></li>
          <li><a href="https://doi.org/10.1145/1460563.1460572">Kittur et Kraut, Harnessing the Wisdom of Crowds in Wikipedia</a></li>
        </ul>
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
          <li><strong>Nouveaux usages.</strong> Carte par section, preuves consultables, liens récurrents entre les articles de l’analyse, chronologie et exports CSV et JSON.</li>
        </ul>
        <p><a href="https://github.com/opinionscience/wikimetron2.0">Dépôt original de Wikimétron 2.0</a></p>
        <p><a href="https://gitlab.wikimedia.org/toolforge-repos/wikirepere">Code de WikiRepère sur GitLab Wikimédia</a></p>
      </section>
    </article>
  );
}
