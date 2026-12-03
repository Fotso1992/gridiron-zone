# Gridiron Zone : site d'actualité NFL en français

Site statique publié sur GitHub Pages (branche `main`, dossier racine).
Les pages sont générées par `python tools/build.py` à partir de `content/articles/*.md`.
Ne jamais modifier à la main `index.html`, `articles/`, `actualite/`, `sitemap.xml`, `news-sitemap.xml`, `rss.xml`, `robots.txt` : ils sont regénérés.
La page d'accueil se modifie dans `template-home.html`.

## Routine de rédaction automatique

1. `python tools/fetch_news.py` liste les actus NFL de Google News des dernières 24 h pas encore traitées, et combien d'articles sont déjà parus sur 24 h.
2. Si 5 articles (ou plus) sont déjà parus sur 24 h, s'arrêter là.
3. Choisir au maximum 2 sujets, les plus importants pour un public francophone : transferts, blessures de joueurs clés, résultats, playoffs, grandes équipes et stars. Éviter le fantasy football, les potins et les sujets déjà couverts sous un autre titre.
4. Pour chaque sujet, lire au moins une source fiable (ESPN, NFL.com, site officiel du club, grands médias US) avec WebSearch / WebFetch. N'écrire que des faits vérifiés dans la source. Ne jamais inventer de chiffres, de citations ni de résultats. En cas de doute, ne pas l'écrire.
5. Rédiger l'article en français, entièrement avec ses propres mots (aucune traduction mot à mot, citations courtes uniquement, attribuées).
6. Créer `content/articles/AAAA-MM-JJ-slug-court.md` (slug en minuscules, sans accents, avec tirets).
7. `python tools/fetch_news.py --mark "Titre exact du flux"` pour chaque sujet traité.
8. `python tools/build.py`, puis `git add -A && git commit -m "Article : <titre>" && git push`.

## Format d'un article

```
---
title: Titre clair de 50 à 70 caractères, avec le nom du joueur ou de l'équipe
description: Résumé de 120 à 160 caractères, qui donne l'info principale.
date: 2026-12-03T18:00:00+01:00
category: Transferts | Blessures | Résultats | Analyse | Playoffs | Universitaire | Draft
teams: KC, LAR        (1 ou 2 codes : ARI ATL BAL BUF CAR CHI CIN CLE DAL DEN DET GB HOU IND JAX KC LAC LAR LV MIA MIN NE NO NYG NYJ PHI PIT SEA SF TB TEN WAS NFL)
source: Nom du média | https://url-de-la-source
---
Chapeau de 2 phrases : l'info principale tout de suite.

## Intertitre qui dit quelque chose
Paragraphes courts...

## Ce qu'il faut retenir
- 3 points clés
```

- 350 à 600 mots, ton journalistique, clair pour un public qui découvre le football américain (expliquer en quelques mots les termes techniques : waivers, running back, playoffs…).
- Noms complets des équipes la première fois (ex. « les Kansas City Chiefs »).
- Markdown supporté : `## intertitre`, `- liste`, `**gras**`, `[lien](https://...)`. Pas d'italique avec `*`.
- Date : heure actuelle en GMT+1 au format ISO.
