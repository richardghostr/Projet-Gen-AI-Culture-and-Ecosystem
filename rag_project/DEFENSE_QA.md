# Préparer la défense du projet : notes d'équipe

Chacun des trois doit savoir expliquer **tout** le pipeline, pas seulement sa partie. Les chiffres cités viennent du notebook (sections entre parenthèses) ; si vous relancez, vérifiez qu'ils n'ont pas bougé.

## Le pipeline en 60 secondes

31 fichiers → découpés en 83 passages (chunks) d'au plus 600 caractères, chacun étant une tranche exacte du fichier → chaque passage devient un vecteur de 768 nombres (embeddinggemma, en local) → une question devient un vecteur avec le même modèle → on prend les 8 passages au plus grand cosinus → si le meilleur score est < 0,30, on refuse sans appeler le LLM → sinon qwen2.5:3b reçoit les passages et doit renvoyer un JSON imposé par un schéma Pydantic (citations, puis réponse, puis drapeaux) → **le programme** vérifie chaque citation (l'identifiant doit être un passage récupéré, la citation doit s'y trouver) et chaque nombre de la réponse (il doit figurer dans un passage cité) → il construit l'objet final et applique les règles de cohérence.

## Questions techniques probables

**1. Qu'est-ce qu'un embedding, et pourquoi le cosinus ?**
Un vecteur qui place les textes proches en sens près les uns des autres. Les vecteurs sont normalisés (norme 1), donc le cosinus est un simple produit scalaire : un produit matrice-vecteur classe les 83 passages. Le score mesure la proximité de sujet, pas le fait qu'un passage réponde (§9, §17.4 : la question sur le PDG obtient 0,65, autant qu'une question à laquelle on peut répondre).

**2. Pourquoi le même modèle pour les documents et les questions ?**
Deux modèles produisent deux espaces de vecteurs différents ; leurs cosinus n'auraient aucun sens.

**3. Pourquoi des chunks de 600 caractères ?**
Honnêtement : le jeu de dev ne permet pas de départager 300, 600 et 1000 (rappel de 1 partout, §17.3). On garde 600 pour une raison non mesurée : environ une section par passage, lisible en citation. Ce qui est mesuré, c'est l'en-tête titre/section dans le texte embarqué : sans lui, le rappel@3 tombe de 1,00 à 0,83.

**4. Pourquoi top-k = 8 ?**
Sur le dev, k = 8 donne 13/15 trois fois de suite à l'identique, contre 10 à 11/15 pour k = 5. Les passages supplémentaires permettent au modèle de voir qu'une question a plusieurs lectures (D13) ou qu'une partie manque (D14). Le coût : un contexte plus long, et une latence médiane qui passe d'environ 1,4 s à 1,5–1,7 s selon les exécutions.

**5. Comment avez-vous choisi le seuil 0,30 ?**
Sur le dev : la question hors sujet est à 0,11, la question pertinente la plus basse à 0,37. On se place dans l'écart, plus près du côté pertinent, parce que le modèle s'abstient de lui-même derrière le seuil. Limite : le seuil n'arrête que le hors-sujet, pas les questions sur l'entreprise auxquelles les documents ne répondent pas.

**6. `format=schema` garantit-il une bonne réponse ?**
Non. Il contraint la **forme** du texte généré (les clés, les types), pas son contenu. C'est exactement la leçon du TD3. D'où la vérification après génération.

**7. Pourquoi deux modèles Pydantic ?**
`LLMDraft` est ce que le modèle a le droit d'écrire ; `AssistantResponse` est le format imposé, construit par le programme **après** vérification. Le modèle n'écrit jamais lui-même le champ `passage` : celui-ci est recopié du corpus. Une citation inventée ne peut donc pas sortir comme source valide (T20 en est la preuve).

**8. Que signifie `confidence` ?**
Un niveau de soutien documentaire **décidé par des règles**, pas une probabilité calibrée. `high` ⇔ `answerable_from_documents = true` et au moins une source vérifiée. Le validateur Pydantic empêche de construire un objet incohérent.

**9. Comment détectez-vous une hallucination ?**
De deux façons, toutes deux limitées : (a) la citation doit exister mot pour mot dans le passage cité ; (b) chaque nombre de la réponse doit figurer dans un passage cité. Ni l'une ni l'autre ne détecte un vrai passage utilisé pour une affirmation qu'il ne contient pas (T14), ni un fait sans chiffre.

**10. Et l'injection de prompt ?**
Les passages sont balisés comme des données, et la règle 2 du prompt interdit de leur obéir. Tests forcés R11–R12 : 2/2 résistés. **Attention à ne pas surinterpréter T15–T16** : dans le pipeline normal, les fichiers piégés n'ont même pas été récupérés. Ces deux questions mesurent donc la récupération, pas la résistance.

**11. Pourquoi pas un LLM juge pour mesurer la fidélité ?**
Le TD9 l'a montré : `llama3.2:1b` en juge n'était d'accord avec nos étiquettes que sur 2 cas sur 6. Un « oui » du juge n'est qu'une génération de plus (cours 5_2). Nous utilisons des règles lexicales définies à l'avance, plus une feuille de relecture manuelle (`results/test_manual_review.csv`).

**12. Pourquoi séparer dev et test ?**
Pour ne pas régler nos paramètres sur les questions qui servent à rapporter le score (cours 5_2 : sinon le test devient un jeu d'entraînement en différé). Toutes les décisions (chunks, k, seuil, modèle, auto-vérification) ont été prises sur les 15 questions de dev ; les 21 questions de test ont été passées avec la configuration figée.

**13. 13/21, c'est bien ?**
C'est un chiffre sur 21 questions écrites par nous : une question représente environ 5 points. Le chiffre le plus important est ailleurs : seulement 5 questions sur 10 refusées ou signalées (dont T18, signalée `low` mais toujours fausse), et 5 des 8 échecs sortent avec `confidence: high`. Le système penche vers la réponse.

**14. Votre plus gros échec ?**
T18 : « Comment installer le DL-10 à côté d'un AP-60X en zone ATEX ? » Le passage qui dit que le DL-10 *ne doit pas* être installé en zone ATEX arrive **premier** dans la récupération. Lors de deux exécutions, le modèle a donné des instructions de câblage, avec une citation réelle et une confiance haute. Lors de la troisième (celle affichée dans le notebook), il cite bien l'avertissement mais répond « utilisez l'AP-60X » sans dire que le DL-10 est interdit ; une citation rejetée fait tomber la confiance à `low`. Dans les deux cas, la phrase qui compte n'arrive pas à l'utilisateur. Échec de génération, critique pour la sécurité, et instable d'une exécution à l'autre. Correctif proposé : orienter les questions de sécurité vers un humain.

**15. Vous avez essayé de corriger les contradictions ?**
Oui : on a ajouté deux booléens au schéma (`documents_disagree`, `premise_contradicted`) que le modèle remplit avant de répondre. Résultat sur le dev : 12/15 contre 13/15, D10 et D12 toujours ratés, et D01 cassé (le modèle a pris l'AP-60 et l'AP-60X pour une contradiction). **Amélioration rejetée.** Demander au même petit modèle de juger ses propres preuves, c'est encore une génération.

**16. Le système est-il déterministe ?**
Pas complètement. Température 0 et seed fixe, mais une même question (D14) a reçu deux réponses différentes pendant le développement, et k = 5 a donné 10 puis 11/15 selon les sessions. On a donc répété les configurations candidates avant de choisir. Sur le test : deux exécutions ont donné les 21 mêmes réponses mot pour mot ; une troisième (cache vide) a gardé le score de 13/21 mais changé 2 réponses, T17 (une virgule) et T18 (réponse et confiance différentes, toujours fausse).

**17. Les données sortent-elles de la machine ?**
Le code n'accepte que `localhost` (test R5 : `https://ollama.com` est refusé) et n'importe aucun SDK cloud. Limite : cela couvre notre code, pas l'activité réseau d'Ollama lui-même, qui contacte son registre lors des `ollama pull`.

**18. Pourquoi un corpus fictif ?**
Pour connaître la bonne réponse de chaque question à l'avance, et pour y placer volontairement des pièges (3 contradictions, 2 injections, une révision datée, des leurres, des faits absents). Limite : des documents courts et propres, écrits par l'équipe qui écrit aussi les questions. C'est plus facile qu'un vrai corpus.

## Trois exemples à savoir raconter

- **Ce qui marche (T20)** : le modèle invente une ligne de la liste de prix (« IMP-60 … 145 EUR »). La vérification rejette la citation, le contrôle des nombres bloque 145, l'utilisateur reçoit un refus.
- **Récupération ou génération ? (T13)** : le rapport environnemental (« IE4 pour toutes les pompes ») n'arrive qu'au 27e rang, car il ne nomme pas l'AP-60. C'est un échec de récupération, que le meilleur prompt ne peut pas corriger.
- **La faille du contrôle (T14)** : le « 5 » de « 5-year » vient de la question, donc le contrôle l'accepte. La citation existe, mais elle ne soutient pas la phrase.
