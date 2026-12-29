# Veolia Compteur v1.23.1 — Correctifs et améliorations de la carte

- Changer la fréquence de synchronisation ne modifie plus l’heure de la dernière synchronisation réussie.
- Si le chargement des totaux de l’année précédente échoue temporairement, il est retenté dès la synchronisation suivante au lieu d’attendre 7 jours.
- La session réseau est détachée proprement au rechargement de l’intégration, et le verrou de ressource de la carte est partagé à la suppression (avec retrait de l’URL supplémentaire en mode YAML).
- Si vous supprimez le prix de base au m³, le capteur **Prix de l’eau** redevient inconnu et le menu **Historique des tarifs** reste accessible pour supprimer d’anciens tarifs datés ; les valeurs saisies dans les réglages sont conservées en cas d’erreur.
- Carte **Veolia Compteur** : la ligne « Prix moyen TTC estimé » n’affiche plus de tiret inutile quand le prix est confirmé, les périodes passées masquent la goutte vide et affichent la moyenne journalière, les week-ends sont discrètement repérés sur le graphique mensuel, le bouton d’actualisation tourne pendant la synchronisation, les onglets se parcourent au clavier et l’éditeur affiche le nom des appareils.
- Les étapes d’installation du README mettent la recherche directe dans le Marketplace en premier.

Aucune reconfiguration nécessaire.

# Veolia Compteur v1.23.0 — La carte est incluse

- La carte pour vos tableaux de bord est maintenant livrée avec l’intégration et se met à jour avec elle. Elle reprend la version 1.8.1 de Veolia Compteur Card, sans changement d’affichage. [Présentation et réglages](https://github.com/damien51/ha-veolia-compteur/blob/main/docs/carte.md)
- **Si vous aviez installé Veolia Compteur Card séparément**, retirez-la du Marketplace après cette mise à jour, puis redémarrez Home Assistant et rechargez votre navigateur. Un avertissement dans **Paramètres → Corrections** vous le rappelle. Vos tableaux de bord et leurs réglages ne changent pas.
- Les formulaires de connexion, de reconnexion et de modification utilisent le champ mot de passe de Home Assistant.

Aucune reconfiguration nécessaire.

# Veolia Compteur v1.22.0 — Démarrage sans attendre Veolia

- Au démarrage de Home Assistant, les derniers relevés enregistrés s’affichent tout de suite et la synchronisation se fait en arrière-plan. Un site Veolia lent ou en panne ne retarde plus le démarrage.
- Jusqu’à la fin de cette synchronisation, les factures, les mensualités et la prochaine synchronisation sont indisponibles. Les coûts prévisionnels le sont aussi si le tarif automatique est activé.
- La toute première synchronisation d’un compteur attend toujours Veolia, car aucun relevé n’est encore enregistré.

Aucune reconfiguration nécessaire.

# Veolia Compteur v1.21.1 — Prélèvement marqué payé en avance

- Veolia peut marquer une mensualité comme payée avant sa date de prélèvement. Elle reste maintenant à venir jusqu’à cette date, au lieu d’être comptée comme payée et de laisser place à la suivante.
- Les capteurs du prochain et du dernier prélèvement, le total payé, la progression et le modèle de notification « Prélèvement à venir » utilisent cette règle.

Aucune reconfiguration nécessaire.

# Veolia Compteur v1.21.0 — Notifications prêtes à l’emploi

- Trois modèles d’automatisation à importer depuis le [README](https://github.com/damien51/ha-veolia-compteur#notifications) : fuite ou surconsommation, relevé en retard et prélèvement à venir. Vous choisissez les téléphones, l’heure et le délai entre deux rappels.
- Les messages ne contiennent pas le numéro d’abonnement.
- Pour les nouvelles installations, 13 capteurs spécialisés sont désactivés par défaut. Ils restent disponibles dans la page de l’appareil. [Liste](https://github.com/damien51/ha-veolia-compteur/blob/main/docs/entites.md#capteurs-désactivés-par-défaut)

Les compteurs déjà installés gardent tous leurs capteurs. Aucune reconfiguration nécessaire.

# Veolia Compteur v1.20.1 — Configuration expliquée et README plus court

- Chaque champ de la connexion et des réglages affiche maintenant une explication, en français et en anglais. Les textes français utilisent partout « vous ».
- Le README est plus court, avec des captures, un exemple d’automatisation, les étapes de désinstallation et un résumé en anglais. Il présente aussi la [carte compagnon](https://github.com/damien51/ha-veolia-compteur-card).
- Les explications détaillées sont conservées dans le dossier [docs](https://github.com/damien51/ha-veolia-compteur/tree/main/docs).

Aucun changement de fonctionnement. Aucune reconfiguration nécessaire.

# Veolia Compteur v1.20.0 — Relevés conservés pendant une panne

- Si Veolia est en panne ou demande une reconnexion, les derniers relevés, coûts et alertes restent affichés, y compris après un redémarrage de Home Assistant. Un mois incomplet n’est jamais présenté comme complet.
- **À vérifier dans vos automatisations :** ces capteurs ne passent plus à « indisponible » pendant une panne. Utilisez l’attribut `sync_status` du capteur **Dernière synchronisation réussie** pour détecter un échec.
- Les factures, les mensualités et la prochaine synchronisation restent indisponibles jusqu’à la reprise. Après un redémarrage pendant la panne, les prévisions utilisent le tarif manuel.
- Les relevés sont enregistrés dans le dossier `.storage` de Home Assistant, sans identifiant, numéro d’abonnement ni facture. Le fichier est supprimé avec l’entrée du compteur.
- Le délai avant une nouvelle actualisation manuelle n’est plus parfois trop long d’une seconde.

La conservation commence à la première synchronisation réussie après la mise à jour. Aucune reconfiguration nécessaire.

# Veolia Compteur v1.19.0 — Factures ignorées et changements de prix

- Une facture d’eau illisible, en double sans référence distincte ou publiée en versions contradictoires ne masque plus les autres. Seule la facture en cause est ignorée.
- Les résultats qui peuvent dépendre d’une facture ignorée restent inconnus : total de l’année concernée, prix moyens, évolutions, dernière facture et tarif automatique des prévisions.
- Le capteur **Montant facturé cette année** indique le nombre de factures ignorées dans l’attribut `ignored_invoices`. Les journaux signalent les factures ignorées et les échecs de lecture des finances, sans donnée personnelle.
- Modifier le prix au m³ puis le rétablir aussitôt ne laisse plus les coûts calculés au prix intermédiaire.

La carte Veolia Compteur affiche le nombre de factures ignorées à partir de la v1.5.0. Aucune reconfiguration nécessaire.

# Veolia Compteur v1.18.2 — Synchronisation au changement d’année

- En janvier, l’absence de totaux Veolia pour la nouvelle année (réponse 404) ne bloque plus la synchronisation. Les relevés journaliers, l’historique d’eau et les coûts continuent d’être importés.
- Les cumuls du mois et de l’année, leurs coûts et les prévisions restent inconnus jusqu’aux premiers totaux, sans jamais être comptés comme zéro.
- Les autres erreurs de Veolia restent signalées. À partir du 1er février, une réponse 404 sur les totaux annuels est de nouveau traitée comme une erreur.
- Nouveaux tests de l’historique du tableau Énergie dans un vrai Home Assistant.

Aucune reconfiguration nécessaire.

# Veolia Compteur v1.18.1 — Tests avec Home Assistant Core

GitHub Actions vérifie les plateformes avec Home Assistant Core et Recorder, notamment l’activation facultative des finances, le bouton d’actualisation et les identifiants des statistiques.

Ces contrôles sont obligatoires avant fusion sur `main`. Aucun changement fonctionnel dans Home Assistant. Aucune reconfiguration nécessaire.

# Veolia Compteur v1.18.0 — Confidentialité, cumuls et synchronisation

- Le capteur de dernière synchronisation expose le résultat du dernier essai et l’heure possible de reprise manuelle. Les erreurs du bouton d’actualisation sont traduites en français et en anglais.

- Calcul partagé des prévisions et des alertes par compteur, renouvelé après synchronisation ou changement des options. Les prévisions tiennent aussi compte du changement de jour.
- Références comparables pour les montants et volumes facturés. Une estimation globale du prix moyen ne produit plus de pourcentage d’évolution.

- Un cumul annuel incomplet ne fournit plus de volume, de coût ou de prévision. Le capteur annuel précise les mois manquants.
- Au changement de mois, les capteurs de cumul attendent les nouvelles données sans requête supplémentaire à Veolia.

- Le capteur Vacances conserve son état, son seuil et le nombre de jours en dépassement. Ses attributs de date sont retirés. Vérifiez les automatisations qui les utilisent.
- L’échéancier détaillé reste accessible en direct. L’intégration demande son exclusion des nouveaux enregistrements de Recorder.
- Les objets de relevés et de statistiques omettent leurs valeurs dans leur représentation de débogage.

# Veolia Compteur v1.17.1 — Correctifs de configuration, finances et relevés

- **Tarifs (options)** : effacer le prix au m³ ou l’abonnement annuel dans les paramètres supprime bien le tarif de base enregistré, et l’édition d’un tarif daté redirige proprement vers le menu si la date ou le tarif de base manque.
- **Finances facultatives** : en cas d’erreur transitoire (`TimeoutError`, `ApiError` ou limitation de débit), la collecte financière n’est plus marquée comme terminée pour la journée et est retentée dès la synchronisation suivante une fois le délai expiré.
- **Délai du relevé** : le capteur `reading_delay` reste disponible pendant une panne de connexion tant que des données sont connues, en cohérence avec `reading_overdue`.
- **Alignement du dernier relevé** : la date et le volume journaliers restent alignés avec l’historique conservé lorsqu’un jour récent est temporairement omis ou reconstitué par l’audit, tout en continuant de rejeter une réponse journalière vide.
- **Validation des alertes et flux** : validation sécurisée des dates d’absence ISO, conversion de `leak_days` en entier et initialisation par défaut de l’état interne des flux de configuration.
- **Qualité et CI** : ajout de la suite de 110 tests unitaires, des contrôles de parité des traductions et de Ruff dans le workflow de validation GitHub Actions.

# Veolia Compteur v1.17.0 — Vérification, synchronisation et prix annuels

- Saisie du code de vérification dans Home Assistant à l’ajout ou à la réauthentification. Suspension des connexions automatiques lorsqu’une intervention est nécessaire.
- Réutilisation de la session entre la vérification, le choix du compteur et le premier chargement. Renouvellement en mémoire avec prise en charge de la rotation des jetons.
- Nouveaux abonnements : synchronisation quotidienne répartie entre 8 h et midi, heure locale. Conservation des choix existants. Changer la fréquence ne déclenche plus de requête immédiate.
- Corrections récentes et finances facultatives une fois par jour en automatique ; comparatif de l’année précédente tous les sept jours et au changement d’année. Temporisation du bouton et espacement progressif des nouvelles tentatives.
- Diagnostics d’authentification limités au type de vérification et à des indicateurs, sans code, identifiant ni jeton.
- Sept capteurs financiers supplémentaires : prix TTC estimés avec et sans abonnement, fiabilité, deux moyennes annuelles pondérées, évolution annuelle et origine du tarif prévisionnel.
- Les moyennes annuelles privilégient les rapprochements uniques des périodes et admettent une facture émise jusqu’à sept jours après la clôture. En cas de correspondance manquante, un calcul de secours utilise les totaux annuels et se signale comme **Estimation globale**. Les trois capteurs précisent leur fiabilité ou le motif d’indisponibilité.
- L’évolution annuelle compare des périodes calendaires comparables à sept jours près, ou les totaux calendaires des deux années pour une estimation globale. Les prévisions n’utilisent jamais ces estimations de secours.
- Tarif automatique facultatif par abonnement, désactivé par défaut. Seules les prévisions à partir de demain sont concernées. Les tarifs datés restent prioritaires et les statistiques de coûts ne sont pas recalculées à l’activation.

**Tests :** les parcours d’authentification et les calculs utilisent des réponses simulées. La réception d’un code par e-mail pour un défi déclaré SMS, la durée des sessions et la fréquence des nouvelles vérifications restent à confirmer selon le portail.

# Veolia Compteur v1.16.0 — Portails régionaux

- Choix parmi 14 portails, avec recherche facultative par nom de commune ou code postal avant la connexion.
- Annuaire séparé des sessions de compte. Les destinations inconnues sont exclues et aucune redirection n’est suivie.
- Les entrées existantes conservent le portail national. La reconnexion utilise le portail enregistré et les historiques de Perpignan sont séparés de ceux du service partagé.
- La télérelève journalière reste nécessaire. La compatibilité des comptes régionaux reste à confirmer sur le terrain.

**Vous utilisez un portail régional ?** [Partagez votre expérience dans le fil de retours](https://github.com/damien51/ha-veolia-compteur/issues/1), même si tout fonctionne. Aucun identifiant, relevé ou montant n’est nécessaire.

# Veolia Compteur v1.15.1 — Factures en double

- Si deux factures ont les mêmes dates et le même montant et qu’une référence manque, les montants restent inconnus quel que soit l’ordre des documents. Deux références distinctes restent comptabilisées séparément.

# Veolia Compteur v1.15.0 — Factures et mensualisation

- Activation volontaire par abonnement : 25 capteurs et un capteur binaire supplémentaires. Les 55 entités de base conservent leurs identifiants.
- Factures TTC, périodes et volumes facturés, totaux annuels disponibles et comparaisons sous conditions de correspondance.
- Échéancier filtré, prochaine échéance et paiements confirmés. Recalcul des échéances à minuit local, sans requête réseau.
- Trois lectures facultatives via le client intégré, avec le même contrôle du contrat, la même limite de reconnexion et le même délai en cas de limitation.

# Veolia Compteur v1.14.0 — Client indépendant et sessions isolées

- Le client intégré remplace `veolia-api`. Il utilise `aiohttp`, déjà fourni par Home Assistant.
- Une session sans cookies par abonnement. Le jeton d’accès reste en mémoire et peut être réutilisé avant son expiration. Les détails du contrat sont vérifiés à chaque synchronisation.
- Destinations HTTPS fixes, vérification des certificats, refus des redirections, limitation de la taille des réponses et arrêt en cas de vérification supplémentaire requise.
- Les données de connexion sont exclues des messages d’erreur du client. L’assistant de configuration libère sa session dès la fin du contrôle.

**Mise à jour :** sauvegardez Home Assistant avant installation et redémarrez-le après la mise à jour. Les entrées, tarifs, entités et statistiques ne nécessitent aucune migration.

# Veolia Compteur v1.13.0 — Connexion et reprise automatique

- Une panne du service d’authentification, une réponse incomplète ou une session expirée ne déclenchent plus à elles seules une demande de mot de passe.
- En cas de refus HTTP 401 pendant une lecture, l’intégration se reconnecte une seule fois par synchronisation. Elle vérifie l’abonnement, le compteur, le point de service et la date du contrat avant de reprendre la période interrompue.
- Les réponses HTTP 429 reportent la synchronisation selon `Retry-After` (secondes ou date HTTP, entre une seconde et un jour). À défaut d’indication exploitable, le délai est de cinq minutes. Le bouton d’actualisation respecte aussi cette pause.
- Le transport HTTP de l’intégration évite la journalisation des en-têtes, des corps de requête et des messages bruts du service, y compris au niveau débogage. L’authentification repose toujours sur `veolia-api` 2.1.1.

**Mise à jour :** sauvegardez Home Assistant avant installation, puis redémarrez-le. Les entités, tarifs et statistiques existants ne nécessitent aucune migration.

# Veolia Compteur v1.12.0 — Alertes, multi-abonnements et statistiques avancées

Cette publication regroupe les développements 1.10, 1.11 et 1.12 depuis la [v1.9.0](https://github.com/damien51/ha-veolia-compteur/releases/tag/v1.9.0). La mise à jour est directe. Chaque compteur dispose de **19 nouvelles entités** : 3 alertes et 16 capteurs de statistiques, soit 55 entités au total.

## Mise à jour

1. Sauvegardez Home Assistant. La version minimale requise est **2026.12.0**.
2. Mettez à jour via HACS ou décompressez `veolia_compteur.zip` dans `custom_components/` pour obtenir `custom_components/veolia_compteur/manifest.json`.
3. Redémarrez Home Assistant et attendez la première synchronisation réussie. Les abonnements déjà configurés conservent leurs identifiants, leurs tarifs et leur historique. Il n’est pas nécessaire de les supprimer ni de les recréer.

## 1.10 — Alertes de consommation

Ouvrez **Configurer → Surconsommation, fuite et vacances** pour régler les seuils.

| Capteur binaire | Déclenchement par défaut |
| --- | --- |
| Surconsommation | Dernière consommation journalière supérieure de plus de 50 % à la moyenne de référence. |
| Suspicion de fuite | Dépassement de plus de 30 % chaque jour pendant 3 jours consécutifs. Durée réglable de 2 à 14 jours. |
| Surconsommation pendant les vacances | Plus de 20 L sur au moins une journée de la période d’absence configurée. |

Les deux premières alertes utilisent les 30 jours **précédant** la période surveillée. Il faut au moins 14 relevés de référence et une moyenne non nulle. Si la référence est insuffisante ou si une journée surveillée manque, le résultat reste inconnu.

Les dates de vacances sont incluses, dans la limite de 366 jours. Un dépassement reste visible après le retour, même si Veolia le publie tardivement. Effacez les deux dates pour désactiver ce suivi.

**Les alertes sont différées.** Elles dépendent de la publication des relevés journaliers et ne confirment pas une fuite en temps réel. Pour recevoir une notification, utilisez le passage du capteur à l’état « Problème » dans une automatisation.

## 1.11 — Plusieurs abonnements, reconfiguration et diagnostics

- **Choix du compteur :** si plusieurs abonnements sont disponibles, sélectionnez le numéro souhaité à l’ajout. Répétez l’opération pour chaque compteur. Les tarifs, alertes et statistiques sont propres à chaque entrée.
- **Association stable :** la synchronisation recherche le numéro configuré, même si Veolia change l’ordre des contrats. Si ce numéro disparaît, l’import s’arrête au lieu d’enregistrer les données d’un autre compteur.
- **Reconfiguration :** utilisez **Reconfigurer** pour changer les identifiants de connexion. Le compte doit toujours donner accès au même abonnement.
- **Diagnostics :** le rapport indique l’état de synchronisation, les échecs consécutifs, le type de la dernière erreur, le nombre et la plage des relevés, les jours manquants et le nombre de tarifs datés. L’intégration n’y inclut pas les identifiants du compte, les volumes, les prix ni les dates de vacances.

## 1.12 — 16 nouveaux capteurs de statistiques

| Groupe | Nouveaux capteurs |
| --- | --- |
| Consommations (3) | Veille du dernier relevé, mois précédent, année précédente. |
| Coûts estimés (2) | Semaine précédente et mois précédent, selon les tarifs applicables aux dates concernées. |
| Évolutions (2) | Variation journalière et évolution annuelle à mois comparables. |
| Records (4) | Minimum et maximum journaliers, minimum et maximum mensuels de l’année en cours. |
| Moyennes (5) | 90 jours, moyenne journalière annuelle, lundi au vendredi, week-end et mois complets. |

### Comment lire les résultats

- **Comparaisons :** la variation journalière exige deux dates consécutives. La comparaison annuelle utilise uniquement les mêmes mois terminés et entièrement couverts par le contrat sur les deux années. L’attribut `mois_compares` indique lesquels. Une référence nulle ne produit pas de pourcentage.
- **Historique :** le total de l’année précédente exige les 12 mois. Si l’archive annuelle est indisponible, la synchronisation des relevés actuels continue. Le coût de la semaine précédente exige 7 journées renseignées.
- **Records :** les attributs `date_releve` et `mois` précisent la première occurrence en cas d’égalité. Les records mensuels et la moyenne des mois complets excluent le mois en cours et les mois de contrat partiels.
- **Moyennes :** les calculs sur 90 jours, en semaine et le week-end ignorent les jours absents et comptent les vrais zéros. L’attribut `jours_comptabilises` précise la taille de l’échantillon. Le détail par jour utilise `jour_iso_1_l` (lundi) à `jour_iso_7_l` (dimanche). La moyenne annuelle repose sur les totaux officiels et les jours calendaires sous contrat jusqu’au dernier relevé.

Les libellés et les formulaires sont disponibles en français et en anglais.

## Vérifications

- 26 tests unitaires sur données synthétiques.
- Vérification des 19 nouvelles entités sur une installation Home Assistant avec un abonnement réel.
- Sélection de plusieurs abonnements vérifiée par simulation, notamment lors d’un changement d’ordre ou de la disparition du contrat sélectionné.

[Consulter les changements depuis la v1.9.0](https://github.com/damien51/ha-veolia-compteur/compare/v1.9.0...v1.12.0)
