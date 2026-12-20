<img src="custom_components/veolia_compteur/brand/icon.png" width="80" alt="">

# Veolia Compteur pour Home Assistant

[![Installer Veolia Compteur depuis le Marketplace](https://my.home-assistant.io/badges/marketplace_repository.svg)](https://my.home-assistant.io/redirect/marketplace_repository/?owner=damien51&repository=ha-veolia-compteur&category=integration)

Suivez votre consommation d’eau, comparez les mêmes jours d’une période à l’autre et estimez vos dépenses. Les relevés sont enregistrés **à la date de consommation**, même si Veolia les publie plusieurs jours plus tard.

Intégration communautaire indépendante de Veolia, en lecture seule. Interface en français et en anglais.

## Avant de commencer

- **Home Assistant 2026.12 ou ultérieur**, avec [Recorder](https://www.home-assistant.io/integrations/recorder/) activé (configuration par défaut).
- Un compte sur le portail national [eau.veolia.fr](https://www.eau.veolia.fr/) et un compteur télérelevé. Vérifiez que vous voyez des consommations **par jour** dans votre espace client.
- L’intégration utilise le **premier abonnement** du compte. Elle ne propose ni sélection entre plusieurs contrats ni saisie d’un code de vérification par e-mail. Les portails locaux distincts ne sont pas pris en charge.

## Installation par le Marketplace

1. Cliquez sur le **bouton bleu en haut de cette page** pour ouvrir Veolia Compteur dans le Marketplace. Connectez GitHub si demandé.
2. Si vous préférez passer par **Paramètres → Marketplace → Ajouter depuis un lien**, collez l’adresse suivante et choisissez **Intégration** si le type est demandé :

   ```text
   https://github.com/damien51/ha-veolia-compteur
   ```

3. Ouvrez **Veolia Compteur**, installez la dernière version, puis redémarrez Home Assistant.
4. **Après le redémarrage**, cliquez sur le bouton ci-dessous ou recherchez **Veolia Compteur** dans **Paramètres → Appareils et services → Ajouter une intégration**.

   [![Configurer Veolia Compteur dans Home Assistant](https://my.home-assistant.io/badges/config_flow_start.svg)](https://my.home-assistant.io/redirect/config_flow_start/?domain=veolia_compteur)

5. Saisissez vos identifiants de l’espace client Veolia dans Home Assistant. Aucun compte développeur Veolia n’est nécessaire.

### Installation manuelle

Téléchargez [veolia_compteur.zip](https://github.com/damien51/ha-veolia-compteur/releases/latest/download/veolia_compteur.zip) sur la [page des versions](https://github.com/damien51/ha-veolia-compteur/releases/latest). Décompressez l’archive et copiez le dossier `veolia_compteur` dans `custom_components` de votre dossier de configuration. Le chemin doit être `custom_components/veolia_compteur/manifest.json`, sans dossier intermédiaire. Redémarrez Home Assistant, puis suivez les étapes 4 et 5.

## Les 20 entités

| Groupe | Informations |
| --- | --- |
| Compteur | Index (m³), dernier volume journalier publié (L), date de ce volume, retard en jours |
| Consommation | Semaine du dernier relevé, semaine précédente, mois et année en cours (m³) |
| Comparaisons | Évolutions hebdomadaire et mensuelle (%) |
| Moyennes | Moyennes journalières sur 7 et 30 jours (L/j) |
| Coûts estimés | Dernier jour publié, semaine du dernier relevé, mois et année (€) |
| Synchronisation | Dernière synchronisation réussie et prochaine synchronisation prévue |
| Surveillance | Capteur binaire « Retard excessif » et bouton « Actualiser les relevés » |

### Synchronisation et alerte

Dans **Veolia Compteur → Configurer**, choisissez un intervalle de **1, 3, 6, 12 ou 24 heures** (6 h par défaut). Le changement d’intervalle lance une synchronisation. Le bouton **Actualiser les relevés** permet de consulter le portail à la demande. Les deux dates de synchronisation figurent dans les diagnostics du compteur. La prochaine heure est indicative et suppose que l’interrogation automatique reste activée.

Une synchronisation réussie indique que Home Assistant a récupéré les données disponibles. Elle ne force pas Veolia à publier une nouvelle journée. Affichez **Dernière consommation journalière publiée** avec sa date ou son attribut `date_releve`.

Le capteur **Retard excessif** s’active si l’âge du relevé dépasse le seuil configuré : avec le réglage initial de 4 jours, il s’active à J+5. Il se recalcule à minuit (heure locale) et lors des mises à jour. Pour recevoir une notification, utilisez le passage de ce capteur à l’état « Problème » comme déclencheur d’une automatisation.

La semaine commence le lundi. Tant que le premier relevé de la semaine suivante n’est pas publié, la semaine affichée reste celle du dernier relevé. Les évolutions comparent uniquement les jours présents dans les deux périodes. Si le volume de référence est nul ou absent, le pourcentage reste inconnu. Les moyennes incluent les relevés à zéro et excluent les jours sans relevé ; l’attribut `jours_comptabilises` indique le nombre de valeurs disponibles.

## Tableau de bord Énergie

Le premier import couvre jusqu’à 12 mois de relevés quotidiens. Les synchronisations suivantes relisent les 35 derniers jours pour intégrer les corrections. La statistique externe conserve les volumes en litres, à minuit heure locale pour chaque jour de consommation.

Dans **Paramètres → Tableaux de bord → Énergie → Consommation d’eau**, ajoutez la source **Veolia Compteur … — Consommation d’eau** (`veolia_compteur:eau_<abonnement>`). Sélectionnez uniquement cette source pour le compteur : ajouter aussi l’index ou une autre intégration pour le même compteur compterait l’eau deux fois.

## Renseigner les tarifs

Dans **Paramètres → Appareils et services → Veolia Compteur → Configurer**, indiquez :

- le **prix TTC du m³**, assainissement et redevances variables compris, hors part fixe ;
- le **montant annuel TTC des abonnements** eau et assainissement, ou `0` pour les exclure.

Les quatre coûts sont inconnus avant la première saisie. Une fois les tarifs enregistrés, les montants se recalculent sans redémarrage. L’abonnement est calculé par jour civil jusqu’au dernier relevé inclus, sur 365 ou 366 jours. Le prix indiqué s’applique à tout le volume de la période. Les changements de tarif en cours d’année et les tranches tarifaires peuvent donc créer un écart avec la facture.

## Aide et confidentialité

L’intégration utilise la bibliothèque [veolia-api de Jezza34000](https://github.com/Jezza34000/veolia-api) et les services de l’espace client. Une évolution du portail peut interrompre la connexion. Les identifiants sont enregistrés dans la configuration de Home Assistant pour les synchronisations avec Veolia.

Si la connexion échoue, vérifiez l’accès au portail national et les éventuelles demandes de vérification sur le site. Pour [signaler un problème](https://github.com/damien51/ha-veolia-compteur/issues), indiquez les versions de Home Assistant et de l’intégration. Masquez vos identifiants, numéros de contrat et de compteur, et toute donnée personnelle.

[Licence MIT](LICENSE)
