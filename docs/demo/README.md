# Démonstration vidéo

Sources de la visite guidée du README, écrites avec [HyperFrames](https://github.com/heygen-com/hyperframes) (Apache 2.0) : chaque plan est une page HTML animée avec GSAP, filmée image par image. Les images viennent du projet lui-même, capturé pendant qu'il tourne : aucune donnée n'est inventée.

| Fichier | Rôle |
|---|---|
| `index.html`, `compositions/*.html` | La visite guidée (35 s, 1920 × 1080, 60 images par seconde), plan par plan ; voir [SPEC.md](SPEC.md) |
| `film/` | Le kit commun des plans : fenêtre, caméra qui fait défiler la page, curseur, surlignage, carte de l'API et légendes |
| `capture/` | Les scripts qui pilotent Edge pour capturer le Prédicteur, le tableau de bord et la documentation de l'API, état par état |

## Refaire la vidéo

Prérequis : le projet lancé (`docker compose up --build`), Microsoft Edge, Node 20 ou plus et Docker.

```bash
cd docs/demo
node capture/predicteur.mjs     # assets/film : le Prédicteur
node capture/services.mjs       # assets/film : le tableau de bord, l'API et sa réponse

npx hyperframes@0.10.29 render --docker --quality high -o renders/visite-guidee.mp4
```

La version du README est ensuite compressée pour GitHub :

```bash
ffmpeg -i renders/visite-guidee.mp4 -c:v libx264 -preset veryslow -crf 26 -tune stillimage \
  -pix_fmt yuv420p -movflags +faststart -an renders/visite-guidee-web.mp4
```

Les captures, les rendus et les planches de relecture ne sont pas versionnés.
