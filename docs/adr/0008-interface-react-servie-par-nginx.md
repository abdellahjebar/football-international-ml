# ADR 0008 : Interface React servie par nginx

- **Statut** : acceptée
- **Date** : 11 décembre 2026

## Contexte

Le tableau de bord Streamlit (ADR 0006) sert l'analyse : équipes, Elo, comparaison et modèle. Il manque un écran centré sur une seule question, « qui va gagner, et pourquoi ? », qui passe par l'API comme le ferait une application cliente. Les composants retenus (GradientDeck) sont écrits en React et TypeScript, et stylés avec Tailwind.

## Décision

- Une interface React dans `web/` : Vite, React 19, TypeScript 6.0, Tailwind 4. TypeScript 7 attendra que typescript-eslint l'accepte.
- Les composants GradientDeck sont copiés dans le projet et adaptés : aucune dépendance à un paquet GradientDeck.
- Les types de l'API sont générés depuis son contrat OpenAPI. La CI échoue si l'API, le contrat et les types divergent.
- Un service Compose `web` : Node construit l'interface, nginx non privilégié la sert, en lecture seule, et redirige `/api` vers l'API. Tout est sur la même origine, donc l'API n'ouvre pas de CORS.
- Mode clair, palette neutre des composants, le bleu de la charte comme seul accent.

## Conséquences

- Un deuxième langage et un deuxième outillage (npm), avec leur job CI « Interface » et Dependabot.
- L'API reste la seule porte vers le modèle : l'interface n'a aucune logique de prédiction.
- Options écartées :
  - faire servir l'interface par FastAPI : une seule image, mais deux rôles mêlés ;
  - un second écran Streamlit : pas de composants React, et pas de vrai client de l'API.
