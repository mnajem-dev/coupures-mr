# Maquettes mobiles — issue #5

Ouvrir `index.html` dans un navigateur depuis le dépôt complet. La feuille `design/tokens.css` fournit les couleurs, la typographie et les dimensions.

## Parcours proposés

- Carte : filtrer les incidents par type, ouvrir une fiche ou accéder au signalement.
- Signalement : choisir eau ou électricité, utiliser le GPS ou sélectionner un quartier, ajouter une photo et un commentaire facultatifs, puis envoyer.
- Détail : afficher le type, le statut, le quartier, le nombre de signalements et l’historique, puis proposer « Moi aussi » et « C’est revenu » selon le statut.

Les données sont fictives. Les commandes de GPS, de photo et d’envoi représentent des étapes du parcours sans accéder aux services du téléphone ni au backend.

Les boutons de langue et de thème permettent de consulter les variantes arabe RTL et sombre. Les libellés et la navigation commune restent à valider avec Hassen.

## Points à confirmer avec Hassen

- Routes et accès depuis la navigation commune.
- Composants partagés, états de chargement, vide et erreur.
- Cohérence des libellés français/arabe et de la disposition RTL.

Les écrans suivent le contrat `docs/api-contract.md`. Les maquettes ne modifient pas les écrans Expo existants.
