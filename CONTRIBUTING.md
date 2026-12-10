# Contribuer

## Flux de travail

1. Chaque changement part d'un **ticket** (issue).
2. On crée une **branche** depuis `main` : `feat/<sujet>`, `fix/<sujet>`, `docs/<sujet>`, `chore/<sujet>`.
3. On ouvre une **pull request** qui référence le ticket (`Closes #12`).
4. La PR est fusionnée par **merge commit** une fois la CI au vert. Personne ne pousse directement sur `main`, ni ne la réécrit.

Les décisions d'architecture sont consignées dans [`docs/adr`](docs/adr).

## Titres de pull request

Le titre de la PR devient le corps du message de fusion. On l'écrit donc **en langage courant**, jamais au format Conventional Commits. Sinon, release-please le lit comme un commit de plus, et le CHANGELOG compte deux fois les mêmes changements.

- Correct : `Données : téléchargement vérifié et nettoyage`
- À éviter : `feat(donnees): ajouter le nettoyage`

Les Conventional Commits restent obligatoires pour les commits de la branche.

## Commits

On suit les [Conventional Commits](https://www.conventionalcommits.org/fr/v1.0.0/), et chaque commit est **signé**.

```
feat(features): calculer l'Elo avant chaque match
fix(cleaning): conserver les deux matchs joués le même jour
test(features): vérifier qu'un score ne modifie pas ses propres variables
```

Types utilisés : `feat`, `fix`, `test`, `docs`, `refactor`, `perf`, `build`, `ci`, `chore`.

## Versions

Les versions suivent [SemVer](https://semver.org/lang/fr/) et sont produites par [release-please](https://github.com/googleapis/release-please) (`.github/workflows/release-please.yml`) :

1. À chaque fusion sur `main`, release-please met à jour une **PR de release**. Elle contient le `CHANGELOG.md` et la version de `pyproject.toml`, déduits des commits : `feat` donne une version mineure, `fix` un correctif, `!` ou `BREAKING CHANGE` une version majeure.
2. Les sections « Fonctionnalités » et « Corrections » du CHANGELOG sont visibles. Les autres types de commits n'y figurent pas.
3. On fusionne la PR de release quand on veut publier. release-please crée alors le tag `vX.Y.Z` et la release GitHub. Les tags `v*` ne peuvent être ni déplacés ni supprimés.

Une PR ouverte par le jeton de GitHub Actions ne déclenche aucun workflow. Le workflow de release lance donc lui-même la CI sur la PR de release (`workflow_dispatch`), pour que les checks obligatoires passent.

## Environnement

Tout tourne dans l'image Docker du projet ([ADR 0002](docs/adr/0002-environnement-docker-versions-verrouillees.md)) :

```bash
docker compose build lab
docker compose run --rm lab pytest --cov    # tests et couverture
docker compose up lab                       # JupyterLab sur http://localhost:8888
```

Sans Docker, avec Python 3.12 :

```bash
pip install --require-hashes -r requirements-dev.txt
pip install --no-deps --no-build-isolation --editable .
pytest --cov
```

## Qualité

Avant d'ouvrir une PR :

- les tests passent, avec au moins 90 % de couverture du package ;
- le lint et le formatage sont propres (`pre-commit run --all-files`) ;
- toute nouvelle règle (nettoyage, variable, métrique) est couverte par un test.

### Intégration continue

Chaque PR déclenche le workflow [CI](.github/workflows/ci.yml). Ses vérifications sont obligatoires pour fusionner :

| Vérification | Contenu |
|---|---|
| Lint | tous les hooks pre-commit (ruff sur le code et les notebooks, fichiers, secrets) |
| Tests | tests du package avec 90 % de couverture minimum |
| Image Docker | construction de l'image, puis tests dans le conteneur |

[CodeQL](.github/workflows/codeql.yml) analyse aussi le code Python et les workflows à chaque PR et chaque semaine. Dependabot propose chaque semaine les mises à jour des actions, des paquets pip et de l'image Docker. Les actions sont épinglées par SHA, et le jeton des workflows est en lecture seule.

### Hooks pre-commit sous Windows avec Smart App Control

Smart App Control bloque les petits exécutables non signés que pip génère pour certains hooks. On ne peut pas lui ajouter d'exception. Sur une machine concernée, on ignore ces hooks en local :

```powershell
$env:SKIP = "check-yaml,check-json,check-toml,check-added-large-files,trailing-whitespace,mixed-line-ending"
```

La CI exécute tous les hooks sous Linux : c'est elle qui fait foi.

## Dépendances

Les dépendances directes se déclarent dans `requirements/base.in` (exécution) ou `requirements/dev.in` (outils), puis on recompile :

```bash
uv pip compile requirements/base.in --generate-hashes --universal --python-version 3.12 -o requirements.txt
uv pip compile requirements/dev.in --generate-hashes --universal --python-version 3.12 -o requirements-dev.txt
```

scikit-learn est épinglé à une version exacte : le mettre à jour impose de réentraîner le modèle ([ADR 0006](docs/adr/0006-sauvegarde-du-modele-et-services.md)).
