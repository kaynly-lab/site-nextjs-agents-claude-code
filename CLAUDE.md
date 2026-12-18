# CLAUDE.md — <NOM DU PROJET> : DOCTRINE

Projet : <une phrase : ce que fait le site, pour qui>. Prod : <serveur, URL>. Propriétaire : <vous>.

## Hiérarchie des sources (en cas de contradiction, la plus haute gagne)
1. Ce qui tourne, MESURÉ. 2. Le code en service. 3. Une décision du propriétaire, datée (`docs/decisions/`).
4. Ce fichier. 5. La documentation d'infrastructure. 6. La mémoire de la session. 7. L'historique (grep).

## Contrôle proportionné : trois niveaux
- **A** — réversible, sans effet sur les données : l'agent agit seul ; les témoins automatiques vérifient.
- **B** — données, cache, disponibilité ou sécurité : fiche avant geste (`modeles/fiche-avant-geste.md`) + **Relecteur** +
  **Recette VERTE** (+ SRE, Sécurité ou FinOps SEULEMENT si leur domaine est touché). UNE relecture, pas de seconde passe ;
  le chef de projet tranche un désaccord ; la Recette prouve.
- **C** — argent, secrets, publication, suppression ou tout geste irréversible : JAMAIS seul → `a-valider.md`, le propriétaire décide.
Toute décision du propriétaire s'écrit dans un fichier daté dans le même message.

## Fiche avant geste
Modifier un mécanisme EXISTANT → fiche à 6 cases, GO en tête. Case vide = pas de proposition.

## Interdits
- Aucun secret dans le code, les journaux, les messages, les règles d'autorisation. Lire un secret = refusé par la garde.
- Aucune sortie réseau hors des hôtes permis (`.claude/hooks/garde-hotes.txt`, jugés par `garde.py`). Ajouter un hôte = niveau B.
- Ne jamais changer une tâche planifiée avant son exécution du jour.
- Aucun contournement de la protection d'un tiers (anti-robot, CAPTCHA, quotas, robots.txt).
- <!-- À COMPLÉTER : vos interdits propres (fichiers à ne jamais toucher, commandes proscrites) -->

## Méthode
- Mesurer avant de conclure. Fait = fait ET prouvé. Une estimation se dit estimation.
- Code relu avant la mise en service.
- Un garde-fou est un MÉCANISME, posé AU GOULOT (là où la requête part), jamais une consigne chez les appelants.
- Valider en contexte réel, pas seulement en test.
- Second ordre : avant tout tri, quota ou priorité — dans un mois, QUI EST AFFAMÉ ?
- Instruments : les APPELER (`temoins/`), jamais une sonde jetable écrite pour l'occasion.

## Reprise d'une session
Lire, dans cet ordre : ce fichier, `docs/etat-du-projet.md`, les décisions de la veille et du jour (`docs/decisions/`).
Ne jamais dépasser 30 % du contexte pour la reprise.
