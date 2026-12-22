# Design system — Coupures.mr

La référence visuelle (couleurs, typographie, composants, règles d'arabe et de droite à gauche) est la page **Coupures.mr — design system** partagée par Mouhamed. Ce dossier en contient les tokens, utilisables directement dans le code.

| Fichier | Pour qui | Comment l'utiliser |
| --- | --- | --- |
| `tokens.json` | source unique | le seul fichier qu'on modifie |
| `tokens.ts` | mobile (Eminou, Hassen) | `import { lightColors, darkColors, spacing, radius, typography } from '../../design/tokens'` |
| `tokens.css` | web (Abdellahi) | importer une fois dans `main.tsx`, puis `var(--brand)`, `var(--space-4)`, classes `.text-body`… ; thème sombre avec `<html data-theme="dark">` |
| `build_tokens.py` | tout le monde | régénère `tokens.ts` et `tokens.css` |

## Changer une couleur ou une taille

1. Modifiez `design/tokens.json`.
2. Lancez `python design/build_tokens.py`.
3. Commitez les trois fichiers dans la même PR. La CI échoue si `tokens.ts` ou `tokens.css` ne correspondent pas à `tokens.json`.
4. Prévenez Mouhamed pour qu'il mette à jour la page du design system.

## Règles à ne pas oublier

- Aucune couleur en dur dans le code (`#14213d`) : toujours un token.
- Texte courant à 16px minimum sur mobile, cibles tactiles de 48px (`spacing.tapMin`).
- Électricité et eau : toujours l'icône **et** le mot, jamais la couleur seule.
- En clair, `power` ne sert pas au texte : utilisez `powerText`.
