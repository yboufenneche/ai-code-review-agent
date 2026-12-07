# GitLab AI Code Review — MVP

Python 3.12, GitLab.com, Ollama. Aucun SDK Python externe. Analyse des ajouts Java par fichier, commentaires inline et rapport JSON. Aucun merge ni approbation automatique.

## Démarrage local

1. Installer Docker et Docker Compose. Copier `.env.example` vers `.env` et renseigner le projet numérique, IID de MR et token GitLab (scope api, compte bot membre du projet avec droits de commentaire). Protéger ce fichier.
2. `docker compose up -d ollama`
3. `docker compose exec ollama ollama pull qwen2.5-coder:7b`
4. `docker compose build reviewer`
5. `docker compose run --rm reviewer` (simulation par défaut). Pour conserver le rapport : `docker compose run --name review-once reviewer` puis `docker cp review-once:/app/review-report.json ./review-report.json` et `docker rm review-once`.
6. Après inspection, passer PUBLISH=true dans .env et relancer. Ollama n'est pas exposé publiquement. Prévoir suffisamment de RAM (16 Go conseillés pour commencer, selon contexte et quantification).

## CI/CD de confiance

Créer un dépôt GitLab privé distinct pour cet agent. Protéger sa branche principale. Installer un runner privé shell dédié, tag private-review, verrouillé à ce dépôt, protégé, avec Python 3.12 et Ollama sur le même hôte (URL localhost). Ne jamais exécuter des jobs de MR non fiables sur ce runner. Configurer GITLAB_TOKEN comme variable masquée et protégée, OLLAMA_MODEL et PUBLISH (false initialement). Restreindre les utilisateurs autorisés à lancer les pipelines et les variables de pipeline. Lancer manuellement sur main avec TARGET_PROJECT_ID et TARGET_MR_IID. Pour automatiser, utiliser un relais webhook de confiance (voir docs/automation.md). Ne pas mettre le token privilégié dans le dépôt applicatif. Le job ne checkout ni n'exécute le code applicatif.

## Tests

`python -m unittest discover -s tests -v`

## Limites

MVP diff-only : pas de récupération des classes associées, pas de RAG, pas de SonarQube intégré. Les fichiers non Java, suppressions seules et diffs trop grands ne sont pas analysés. La détection de secrets est heuristique et ne garantit pas leur exclusion. Le modèle peut produire des erreurs et des faux positifs. Les commentaires sont dédupliqués par commit, fichier, ligne et titre, pas sémantiquement. Une course reste possible entre vérification du SHA et publication. Les anciens commentaires ne sont pas supprimés. Aucun score de conformité. Les tests simulent GitLab et Ollama ; une validation réelle est nécessaire. Les images Docker et le modèle doivent être épinglés par digest avant production.
