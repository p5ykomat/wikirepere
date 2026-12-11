import React from 'react';
import './wikiRepereResults.css';

export default function MethodPage() {
  return (
    <article className="wr-report" aria-labelledby="method-title">
      <header className="wr-report-header">
        <div>
          <h2 id="method-title">Comment fonctionne l’analyse d’articles ?</h2>
          <p>Les sources, indicateurs et comparaisons de l’analyse d’articles.</p>
        </div>
        <a href="/analyser#resultats">Revenir à l’analyse</a>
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

      <section className="wr-panel" id="decouverte">
        <h3>Découvrir des passages sans choisir d’article</h3>
        <p>Pour chaque créneau de 6 heures, WikiRepère consulte jusqu’à 40 entrées signalées comme annulées par MediaWiki et lit jusqu’à deux modifications sur des articles différents. Il retient le premier extrait exploitable de chaque modification lue. La date affichée est celle de l’ajout original.</p>
        <p>Le rapport distingue les répétitions exactes des rapprochements proposés par MiniLM et interprétés par Qwen. En cas d’indisponibilité de MiniLM, il compare les mots en commun. Une annulation et une ressemblance servent à retrouver les modifications à lire et leur contexte.</p>
        <p>La recherche couvre de 1 à 7 jours dans les 30 derniers jours sur Wikipédia en français. Le rapport indique combien de créneaux et de modifications ont pu être lus.</p>
        <a href="/decouvrir">Ouvrir le module de découverte</a>
      </section>

      <section className="wr-panel" id="suivi">
        <h3>Suivre un extrait ou une adresse</h3>
        <p>La recherche part d’un extrait public ou d’une adresse Web exacte. Elle échantillonne des modifications récentes, qu’elles aient été annulées ou non, et examine aussi l’historique d’un maximum de quatre articles suggérés par la recherche ou l’index des liens. Les mêmes articles sont vérifiés pour les quatre journées.</p>
        <p>Les passages identiques et les reformulations jugées équivalentes par Qwen comptent dans le suivi. Le rapport présente aussi les relations incertaines à relire. La vérification de présence cherche les formulations exactes retenues dans des révisions actuelles. Pour les adresses, le rapport distingue les ajouts, les retraits dans les diffs et les pages qui citent encore le lien selon l’index.</p>
        <p>La journée étudiée est comparée aux mêmes jours des trois semaines précédentes. Une hausse est signalée à partir de trois articles et d’un nombre supérieur aux trois jours de référence, lorsque la couverture permet la comparaison. Les nombres décrivent l’échantillon examiné.</p>
      </section>

      <section className="wr-panel">
        <h3>Lire la carte d’attention</h3>
        <dl>
          <dt>Notes avec un lien signalé</dt>
          <dd>Le pourcentage indique la part des notes avec une adresse qui correspond à une règle de blocage examinée ou à la section Cite Unseen issue de Wikipédia en anglais. Une note présente dans plusieurs listes compte une fois. Les preuves indiquent les listes et règles correspondantes.</dd>
          <dt>Règles de blocage examinées</dt>
          <dd>Pour chaque liste de blocage, le rapport donne le total des règles, celles que WikiRepère sait appliquer, celles qu’il écarte et celles qui correspondent à au moins un lien externe de l’article, notes comprises.</dd>
          <dt>Contrôle complet des liens</dt>
          <dd>Le bouton « Vérifier les liens de l’article » demande au filtre anti-spam de Wikipédia de contrôler les adresses de la révision analysée. WikiRepère teste aussi les motifs simples et complexes des listes publiques avec PCRE2 et indique les lignes retrouvées, dont les exceptions locales. Le rapport indique les règles invalides, les tests interrompus et les adresses sans réponse officielle.</dd>
          <dt>Notes citant un site de l’Observatoire des sources</dt>
          <dd>Sur Wikipédia en français, le second pourcentage compte les notes qui citent un site répertorié dans l’Observatoire. La fiche de la communauté donne l’avis et son contexte. La présence d’une fiche ne présume pas de cet avis.</dd>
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

      <section className="wr-panel" id="sources-des-regles">
        <h3>Comment le scanner vérifie les liens</h3>
        <p>Ouvrez le <a href="/liens">scanner de liens</a> avec le titre ou l’URL d’un article. Vous pouvez aussi le lancer depuis la carte d’attention. Il vérifie les liens externes et les notes, puis affiche la règle, l’exception ou la fiche éditoriale qui correspond à chaque adresse.</p>
        <p>Le contrôle relit les listes de blocage et les exceptions à chaque lancement. Le <a href="/liens#catalogue">catalogue des listes</a> indique la dernière vérification quotidienne, les versions consultées et les changements relevés. En cas d’échec, il conserve et date le dernier relevé réussi.</p>
        <ul>
          <li><a href="https://fr.wikipedia.org/wiki/Sp%C3%A9cial:Configuration_communautaire/BlockedDomain">Domaines externes bloqués</a> et <a href="https://meta.wikimedia.org/wiki/MediaWiki:BlockedExternalDomains.json">domaines bloqués à l’échelle de Wikimédia</a>. Listes structurées de noms de domaine.</li>
          <li><a href="https://fr.wikipedia.org/wiki/MediaWiki:Spam-blacklist">Anti-spam local</a> et <a href="https://meta.wikimedia.org/wiki/Spam_blacklist">anti-spam commun aux projets Wikimédia</a>. Règles qui peuvent cibler des adresses plus précises.</li>
          <li><a href="https://fr.wikipedia.org/wiki/MediaWiki:Spam-whitelist">Exceptions locales</a>. Adresses autorisées par le filtre anti-spam dans certaines conditions.</li>
          <li><a href="https://www.mediawiki.org/wiki/Extension:SpamBlacklist/API">API anti-spam</a>. Résultat du contrôle d’une adresse par Wikipédia.</li>
          <li><a href="https://fr.wikipedia.org/wiki/Discussion_MediaWiki:Spam-blacklist">Demandes d’intervention</a>. Le catalogue suit les révisions des pages de discussion. Seules les listes actives déterminent l’application des règles.</li>
        </ul>
        <p>L’<a href="https://fr.wikipedia.org/wiki/Wikip%C3%A9dia:Observatoire_des_sources">Observatoire des sources</a> renvoie aux discussions de la communauté francophone. <a href="https://meta.wikimedia.org/wiki/Cite_Unseen/sources/enRSP#enRspBlacklisted">Cite Unseen</a> fournit un repère issu de Wikipédia en anglais. Pour <a href="https://fr.wikipedia.org/wiki/Wikip%C3%A9dia:No%C3%ABl_sans_IA">Noël sans IA</a>, le catalogue reprend les entrées publiées et le scanner relie chaque domaine retrouvé à sa fiche. Ces informations figurent dans les repères éditoriaux.</p>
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

      <section className="wr-panel" id="analyses-complementaires">
        <h3>Analyses complémentaires</h3>
        <p>La progression montre les articles ou lots dont le traitement est terminé. Une source indisponible est signalée dans le rapport.</p>
        <dl>
          <dt>Passages identiques et passages proches</dt>
          <dd>WikiRepère examine jusqu’à six passages de lignes ajoutées puis annulées par article. Il repère les répétitions exactes entre articles, après normalisation de la casse et des espaces. MiniLM compare ensuite le sens des passages. Si MiniLM est indisponible, la sélection utilise les mots en commun. Le score de proximité sert à classer les dossiers à lire.</dd>
          <dt>Relation proposée et synthèse des échanges</dt>
          <dd>Qwen sur Lift Wing classe jusqu’à cinq paires parmi même affirmation, même sujet, contradiction possible et incertain. Pour chaque article, il peut aussi résumer jusqu’à huit modifications publiques dans les quatre fils les plus actifs disposant d’extraits exploitables. Le rapport donne les liens et la taille de l’échantillon.</dd>
          <dt>Références et signaux Enterprise</dt>
          <dd>Pour Wikipédia en français, les références structurées sont comparées à révision identique avec les notes MediaWiki. Les prédictions disponibles concernent la révocation d’une modification, le retrait d’une référence et le besoin de citations. Elles renseignent sur la révision indiquée.</dd>
          <dt>Licences et données</dt>
          <dd>MiniLM et les poids Qwen3-14B-FP8 sont publiés sous Apache 2.0. MiniLM utilise un build CPU d’ONNX Runtime et SentencePiece issus de Debian. Qwen s’exécute chez Wikimédia. Les diffs de Wikipédia conservent leurs liens de révision. Le code WikiRepère est sous GNU AGPL v3 ou ultérieure.</dd>
        </dl>
        <ul>
          <li><a href="https://huggingface.co/sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2/tree/e8f8c211226b894fcb81acc59f3b34ba3efd5f42">MiniLM, poids et licence</a></li>
          <li><a href="https://packages.debian.org/source/trixie/onnxruntime">Build CPU Debian, sources et notices</a></li>
          <li><a href="https://huggingface.co/Qwen/Qwen3-14B-FP8">Qwen3-14B-FP8, poids et licence</a> · <a href="https://wikitech.wikimedia.org/wiki/Machine_Learning/LiftWing/Large_Language_Models">Accès Lift Wing</a></li>
          <li><a href="https://meta.wikimedia.org/wiki/Wikimedia_Enterprise/Access">Accès communautaire Enterprise</a> · <a href="https://enterprise.wikimedia.com/docs/credibility-signals/">Définition des signaux</a></li>
        </ul>
        <h4>Travaux qui éclairent la méthode</h4>
        <ul>
          <li>Yasseri et ses collègues ont étudié la dynamique des annulations. La carte présente les diff publics et situe les périodes de reprise. <a href="https://doi.org/10.1371/journal.pone.0038869">Dynamics of Conflicts in Wikipedia</a></li>
          <li>Kittur et Kraut ont étudié la coordination éditoriale. La discussion est lisible à côté des modifications pour retrouver le contexte. <a href="https://doi.org/10.1145/1460563.1460572">Quality through coordination</a></li>
          <li>XNLI formalise les relations entre phrases dans plusieurs langues. Cette distinction guide le choix des catégories et les essais sur des paires françaises. <a href="https://aclanthology.org/D18-1269/">Étude XNLI</a></li>
        </ul>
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
