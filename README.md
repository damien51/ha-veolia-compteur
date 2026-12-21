<img src="custom_components/veolia_compteur/brand/icon.png" width="80" alt="">

# Veolia Compteur pour Home Assistant

[![Ajouter Veolia Compteur au Marketplace](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/marketplace_repository/?owner=damien51&repository=ha-veolia-compteur&category=integration)

Suivez votre consommation d’eau, comparez les mêmes jours d’une période à l’autre et estimez vos dépenses. Les volumes sont enregistrés **à la date indiquée par Veolia**, même si leur publication intervient plusieurs jours plus tard.

Intégration communautaire indépendante de Veolia, en lecture seule. Interface en français et en anglais.

> **Vous utilisez l’un des [13 portails régionaux](#portails-veolia) ?** [Indiquez-nous ce qui fonctionne ou bloque](https://github.com/damien51/ha-veolia-compteur/issues/1) : sélection du portail, connexion et relevés journaliers. Un retour positif est tout aussi utile. Le fil est public : ne partagez ni données personnelles, ni relevés, ni montants.

## Avant de commencer

- **Home Assistant 2026.12 ou ultérieur**, avec [Recorder](https://www.home-assistant.io/integrations/recorder/) activé (configuration par défaut).
- Un compte sur l’un des [portails proposés](#portails-veolia) et un compteur télérelevé. Vérifiez que vous voyez des consommations **par jour** dans votre espace client. Les volumes facturés seuls ne suffisent pas.
- Ajoutez une entrée par abonnement. Si le portail exige un code de vérification supplémentaire (SMS ou e-mail), la connexion s’arrête.

## Installation par le Marketplace

1. Dans Home Assistant, ouvrez **Paramètres → Marketplace → Ajouter depuis un lien**. Connectez GitHub si demandé.
2. Collez l’adresse suivante et choisissez **Intégration** si le type est demandé :

   ```text
   https://github.com/damien51/ha-veolia-compteur
   ```

3. Ouvrez **Veolia Compteur**, installez la dernière version, puis redémarrez Home Assistant.
4. **Après le redémarrage**, cliquez sur le bouton ci-dessous ou recherchez **Veolia Compteur** dans **Paramètres → Appareils et services → Ajouter une intégration**.

   [![Configurer Veolia Compteur dans Home Assistant](https://my.home-assistant.io/badges/config_flow_start.svg)](https://my.home-assistant.io/redirect/config_flow_start/?domain=veolia_compteur)

5. Sélectionnez votre espace client puis saisissez ses identifiants dans Home Assistant. Aucun compte développeur Veolia n’est nécessaire.

### Portails Veolia

Depuis la v1.16.0, l’assistant propose deux parcours :

- **Choisir un portail** : sélectionnez l’espace client indiqué sur votre facture. Veolia France est proposé par défaut.
- **Rechercher par commune ou code postal** : saisissez la commune du compteur ou ses cinq chiffres, puis sélectionnez la commune dans les résultats. Vérifiez le portail proposé avant de vous connecter. Seules les communes associées à un portail connu sont proposées. Si l’annuaire est indisponible, validez le champ vide pour passer au choix manuel.

| Espace client | Site |
| --- | --- |
| Veolia France | `eau.veolia.fr` |
| Atlantic’Eau | `atlantic-eau.monespace.eau.veolia.fr` |
| BRIVAL – Ouest Briard | `brivalsmaepob.monespace.eau.veolia.fr` |
| C Mon O | `c-mon-o.monespace.eau.veolia.fr` |
| Calléo | `eaudelacall.monespace.eau.veolia.fr` |
| Eau de Toulouse Métropole | `eaudetm.monespace.eau.veolia.fr` |
| Eau du Coquelicot | `coquelicot.monespace.eau.veolia.fr` |
| Eaux de Dinan | `eaux-de-dinan.monespace.eau.veolia.fr` |
| Nantes Métropole | `nantes-metropole.monespace.eau.veolia.fr` |
| Odici | `odici.monespace.eau.veolia.fr` |
| Perpignan Méditerranée | `www.ea-pm.fr` |
| So’Bass | `sobass.monespace.eau.veolia.fr` |
| Valyo | `valyo.monespace.eau.veolia.fr` |
| Vendée Eau (secteurs gérés par Veolia) | `monespace85.eau.veolia.fr` |

Ces 14 destinations ont été retrouvées dans l’annuaire public de Veolia. La connexion, la télérelève et les finances restent à confirmer selon les contrats régionaux. Références communautaires des applications publiques : [Gladys Veolia](https://github.com/prohand/gladys-veolia/blob/bb8481dad6ac65361f8d5266310a787c005fbbb1/src/veolia/portals.js) et [foXaCe](https://github.com/foXaCe/veolia-api/blob/b9ef0e33550c1a0c871ca49c36d737076a07c880/veolia_api/portals.py). Le client de cette intégration fonctionne indépendamment de ces projets.

**Mise à jour :** les entrées existantes conservent le portail national et leurs identifiants, sans migration. La reconnexion et la reconfiguration conservent le portail et l’abonnement enregistrés. Les portails partageant le même service ne peuvent pas ajouter deux fois le même numéro d’abonnement. Perpignan dispose d’un service distinct : ses identifiants Home Assistant portent le préfixe `pmm_` pour séparer les historiques.

### Plusieurs compteurs et diagnostics (1.11.0)

Si le compte propose plusieurs abonnements exploitables, sélectionnez un numéro, puis répétez **Ajouter une intégration** pour les autres compteurs. Chaque entrée conserve ses propres tarifs, alertes et statistiques. L’ordre des contrats dans le portail ne change pas cette association.

Utilisez **Reconfigurer** pour changer les identifiants du même abonnement. Si ce dernier disparaît du compte, la synchronisation s’arrête au lieu d’importer un autre compteur. Pour un autre contrat, ajoutez une nouvelle entrée.

**Télécharger les diagnostics** fournit la plage et le nombre des relevés, les jours manquants, le nombre de tarifs datés et les échecs de synchronisation depuis le chargement (compteur consécutif et type de la dernière erreur). Le rapport de l’intégration exclut les identifiants, montants, volumes et dates d’absence.

### Installation manuelle

Téléchargez [veolia_compteur.zip](https://github.com/damien51/ha-veolia-compteur/releases/latest/download/veolia_compteur.zip) sur la [page des versions](https://github.com/damien51/ha-veolia-compteur/releases/latest). Décompressez l’archive et copiez le dossier `veolia_compteur` dans `custom_components` de votre dossier de configuration. Le chemin doit être `custom_components/veolia_compteur/manifest.json`, sans dossier intermédiaire. Redémarrez Home Assistant, puis suivez les étapes 4 et 5.

## Les 55 entités de base

| Groupe | Informations |
| --- | --- |
| Compteur | Index (m³), dernier volume journalier publié (L), date du relevé, retard en jours |
| Consommation | Semaine du dernier relevé, semaine précédente, mois et année en cours (m³) |
| Comparaisons | Évolutions hebdomadaire et mensuelle (%) |
| Moyennes | Moyennes journalières sur 7 et 30 jours (L/j) |
| Prix de l’eau | Tarif variable TTC en EUR/m³, hors abonnement |
| Coûts estimés | Dernier jour publié, semaine du dernier relevé, mois et année (€) |
| Synchronisation | Dernière synchronisation réussie et prochaine synchronisation prévue |
| Surveillance | Capteur binaire « Retard excessif » et bouton « Actualiser les relevés » |

### Statistiques avancées (1.12.0)

- La veille du dernier relevé et son évolution utilisent deux dates consécutives. Une référence nulle ou absente ne donne pas de pourcentage. Le coût de la semaine précédente exige sept relevés.
- Le mois précédent, son coût et l’année précédente reposent sur les totaux officiels. L’année précédente nécessite douze mois de contrat et de données. L’évolution annuelle compare seulement les mêmes mois terminés disponibles en entier pour les deux années (`mois_compares`). Les totaux de l’année précédente sont demandés au plus une fois par jour par chargement, sans créer de statistiques supplémentaires dans Énergie.
- Les quatre records couvrent l’année en cours. Les attributs `date_releve` et `mois` indiquent la première occurrence. Le mois courant et les mois de contrat incomplets sont exclus des records et de la moyenne mensuelle.
- Les moyennes sur 90 jours, du lundi au vendredi et du week-end ignorent les dates manquantes mais comptent les vrais zéros. Les deux dernières couvrent l’année en cours avec le détail par jour (`jour_iso_1_l` pour lundi à `jour_iso_7_l` pour dimanche). La moyenne journalière annuelle utilise les cumuls officiels et les jours calendaires sous contrat jusqu’au relevé.

### Prévisions (1.8.0)

Huit capteurs indiquent la moyenne journalière du mois (L/j), les volumes projetés et restants du mois et de l’année (m³), les deux coûts projetés et le coût mensuel moyen (€). Les volumes restants commencent **le lendemain du dernier relevé publié**, même si la publication est en retard. Les prévisions ne sont pas ajoutées aux statistiques du tableau Énergie.

- Mois : le cumul officiel divisé par les jours écoulés sous contrat donne la moyenne utilisée jusqu’à la fin du mois.
- Année : au cumul officiel s’ajoute la moyenne des 30 derniers jours multipliée par les jours restants. Les totaux de tous les mois sous contrat et 30 jours de volumes sont nécessaires (sauf au 31 décembre pour la moyenne glissante).
- Coûts : tarifs applicables à chaque date, changements futurs inclus, et abonnement au prorata des jours sous contrat (365 ou 366 jours). Le coût mensuel moyen est le coût annuel projeté divisé par le nombre de mois sous contrat, mois partiel inclus.

Sans relevé du mois en cours, les prévisions restent inconnues. Sans tarif, seuls les coûts sont inconnus.

### Alertes différées (1.10.0)

**Configurer → Surconsommation, fuite et vacances** permet de personnaliser trois capteurs binaires. Par défaut, la surconsommation signale un dépassement de 50 % sur la dernière journée publiée. La suspicion de fuite demande une hausse de plus de 30 % chaque jour pendant trois jours consécutifs. La référence est la moyenne des 30 jours précédant la période surveillée (14 valeurs minimum, moyenne non nulle). Une journée manquante dans la série surveillée donne un résultat inconnu.

Pour les vacances, renseignez les dates incluses et la limite quotidienne (20 L par défaut). Le capteur conserve tout dépassement de la période, même publié après le retour. Effacez les deux dates pour le désactiver. Ces indicateurs utilisent les données différées, ne prouvent pas une fuite et ne déclenchent aucune notification automatique.

### Cohérence et fiabilité (1.7.3)

Les écarts mensuel et annuel sont la somme des volumes journaliers disponibles moins les totaux Veolia, en litres. Le pourcentage annuel utilise le total officiel comme référence (inconnu si nul). Si un mois entier manque, l’écart annuel reste inconnu. L’alerte signale les écarts même s’ils se compensent, les doublons contradictoires ou les journées manquantes après rapprochement.

Les deux compteurs de jours couvrent l’année en cours depuis le début du contrat au plus tôt, jusqu’au dernier volume connu. « Journées absentes de l’API » détaille les volumes publiés (nombre), conservés et reconstitués, ainsi que les candidats calculés par différence d’index. « Journées manquantes dans l’historique » liste les dates encore sans volume. L’historique correspond aux données fusionnées avant écriture dans Home Assistant.

Seul un jour isolé absent de son mois peut être reconstitué : la différence des index qui l’encadrent, moins le volume de la veille, doit être positive ou nulle et correspondre exactement au solde du mois. Un volume conservé différent n’est jamais remplacé par ce calcul. Une publication ultérieure de Veolia est prioritaire. La fiabilité indique le code brut du dernier index et la répartition des codes sur la période importée, sans supposer leur sens.

### Synchronisation et alerte

Dans **Veolia Compteur → Configurer**, choisissez un intervalle de **1, 3, 6, 12 ou 24 heures** (6 h par défaut). Le changement d’intervalle lance une synchronisation. Le bouton **Actualiser les relevés** permet de consulter le portail à la demande. Les deux dates de synchronisation figurent dans les diagnostics du compteur. La prochaine heure est indicative et suppose que l’interrogation automatique reste activée.

Une synchronisation réussie indique que Home Assistant a récupéré les données disponibles. Elle ne force pas Veolia à publier une nouvelle journée. Affichez **Dernière consommation journalière publiée** avec sa date ou son attribut `date_releve`.

Le capteur **Retard excessif** s’active si l’âge du relevé dépasse le seuil configuré : avec le réglage initial de 4 jours, il s’active à J+5. Il se recalcule à minuit (heure locale) et lors des mises à jour. Pour recevoir une notification, utilisez le passage de ce capteur à l’état « Problème » comme déclencheur d’une automatisation.

La semaine commence le lundi. Tant que le premier relevé de la semaine suivante n’est pas publié, la semaine affichée reste celle du dernier relevé. Les évolutions comparent uniquement les jours présents dans les deux périodes. Si le volume de référence est nul ou absent, le pourcentage reste inconnu. Les moyennes incluent les relevés à zéro et excluent les jours sans relevé ; l’attribut `jours_comptabilises` indique le nombre de valeurs disponibles.

## Factures et mensualisation (option, v1.15.0)

Dans **Paramètres → Appareils et services → Veolia Compteur → Configurer → Factures et mensualisation**, activez les finances pour le compteur choisi. Le changement recharge cet abonnement. L’option est désactivée par défaut, y compris lors d’une mise à jour. Tant qu’elle est désactivée, aucune des trois lectures supplémentaires n’est effectuée.

L’option ajoute **25 capteurs et un capteur binaire**. Home Assistant peut enregistrer leurs valeurs et attributs dans Recorder. Les utilisateurs ayant accès aux entités peuvent consulter les dates et les montants. La désactivation arrête l’import, sans effacer l’historique déjà enregistré. Aucun PDF ni lien de téléchargement n’est importé.

| Groupe | Informations |
| --- | --- |
| Factures d’eau | Montant TTC et date de la dernière facture, montants de cette année et de l’année précédente |
| Volumes facturés | Dernier volume, index et dates de période, volumes de cette année et de l’année précédente |
| Comparaisons | Relevés moins volume facturé (m³), prix moyen TTC (€/m³), facture moins estimation (€) |
| Mensualités | Échéances à venir (oui/non), montant habituel, dates et montants de la prochaine échéance et du dernier paiement confirmé |
| Échéancier | Nombre et montant total des échéances, nombre et montant à venir, total payé confirmé, progression financière et date de fin |

Les montants annuels regroupent les factures d’eau disponibles (`CFAEAU`) par **année d’émission** ; les volumes sont regroupés par **année de fin de période**, sans prorata. Les archives peuvent être partielles. Une facture n’est pas un paiement et son solde ne sert pas à déduire un impayé. Si plusieurs factures ont la même dernière date, le montant de la dernière reste inconnu.

Le calcul des écarts de volume exige tous les relevés journaliers de la période, du jour de l’index initial inclus au jour de l’index final exclu. Seule une facture unique donnant explicitement ces deux mêmes dates permet le rapprochement financier. À défaut, le prix moyen et l’écart en euros restent inconnus. Le prix moyen inclut les parts fixes et ne remplace jamais le tarif saisi. L’écart en euros nécessite aussi des relevés complets et un tarif ; il tient compte des tarifs datés et du prorata de l’abonnement.

Le capteur **Total des mensualités** expose l’attribut `schedule` (date, montant et état normalisé). Seul `paid` confirme un paiement. Une échéance non confirmée datée d’aujourd’hui ou plus tard est classée à venir ; une date passée ne prouve ni le paiement ni le rejet. Les annulations, rejets et échecs reconnus sont exclus des totaux. La progression divise les paiements confirmés par le total de l’échéancier. Chaque montant est additionné au centime ; la mensualité habituelle est le montant le plus fréquent, uniquement s’il est unique.

Une absence de plan signalée par Veolia est distincte d’une erreur de lecture. En cas d’indisponibilité d’une source financière, ses données restent inconnues sans bloquer l’import des consommations. La [carte Veolia Compteur](https://github.com/damien51/ha-veolia-compteur-card) à partir de la v1.1.0 propose alors un onglet **Finances** pour les abonnements activés.

## Tableau de bord Énergie

Au chargement, l’intégration relit jusqu’à 12 mois de relevés quotidiens. Les synchronisations suivantes actualisent les mois couvrant les 35 derniers jours et gardent les autres en mémoire. Minuit, heure locale, sert à classer les volumes journaliers en litres et ne représente pas l’heure physique du relevé.

**Depuis la v1.7.1 :** sauvegardez Home Assistant avant la mise à jour, puis redémarrez-le. À la première synchronisation réussie, la v1.7.2 annule le décalage d’un jour de la v1.7.1, conserve les volumes absents de la réponse actuelle et recalcule les coûts si un tarif est configuré. Les versions antérieures à la v1.7.1 utilisaient déjà la date correcte.

Dans **Paramètres → Tableaux de bord → Énergie → Consommation d’eau**, modifiez la source existante du compteur ou ajoutez-en une s’il n’y en a pas encore.

1. **Consommation d’eau** : sélectionnez **Veolia Compteur … — Consommation d’eau** (`veolia_compteur:eau_<abonnement>`). N’ajoutez pas aussi l’index du même compteur.
2. **Débit d’eau** : laissez ce champ vide. Le portail fournit des volumes journaliers.
3. **Suivi des coûts** : après avoir renseigné les tarifs ci-dessous, choisissez l’option de suivi des coûts totaux et sélectionnez **Veolia Compteur … — Coût de l’eau** (`veolia_compteur:cout_<abonnement>`). Le capteur **Prix de l’eau** affiche le tarif unitaire ; le coût total inclut déjà la part fixe.

L’historique en euros est estimé à partir des relevés journaliers. L’abonnement est compté une seule fois par jour du contrat dans la période importée, jusqu’à la dernière journée de consommation incluse. Si une journée manque entre deux relevés, seule la part fixe est comptée pour cette journée en attendant le volume. Une correction reçue de Veolia met à jour le coût du jour et les cumuls suivants.

## Renseigner les tarifs

Dans **Paramètres → Appareils et services → Veolia Compteur → Configurer → Synchronisation et tarif de base**, indiquez :

- le **prix TTC du m³**, assainissement et redevances variables compris, hors part fixe ;
- le **montant annuel TTC des abonnements** eau et assainissement, ou `0` pour les exclure.

Sans prix au m³, les coûts restent inconnus et la statistique de coût n’est pas créée. L’abonnement est réparti sur 365 ou 366 jours.

### Historique des tarifs (1.9.0)

Le tarif déjà configuré devient le tarif de base. Pour une évolution, choisissez **Ajouter un tarif daté** dans **Configurer**. La date d’effet est incluse. Le prix et l’abonnement sont préremplis avec les valeurs applicables à cette date. Chaque période conserve ses deux montants jusqu’à la suivante. Le capteur de prix bascule à minuit local, indépendamment du retard de publication.

Dans **Consulter ou modifier l’historique**, sélectionnez une période pour corriger ses montants, déplacer sa date ou confirmer sa suppression. Le tarif précédent reprend alors effet. **Le recalcul des statistiques de coût couvre au maximum 12 mois calendaires**, mois courant inclus, sans redémarrage. Les statistiques antérieures sont conservées.

Pour un mois à prix variable, le coût mensuel et le coût annuel utilisent les volumes de chaque jour. Si les jours sont incomplets ou leur somme diffère du total officiel de ce mois, ces coûts et leurs projections restent inconnus. Les statistiques Énergie continuent de valoriser les volumes journaliers disponibles. Les tranches tarifaires ne sont pas prises en charge.

## Aide et confidentialité

Depuis la v1.14.0, l’intégration utilise son propre client de lecture du portail national, avec `aiohttp` fourni par Home Assistant. Merci à [Jezza34000 pour veolia-api](https://github.com/Jezza34000/veolia-api), la bibliothèque utilisée jusqu’à la v1.13.0. Une évolution du portail peut interrompre la connexion.

- La recherche facultative transmet uniquement le texte de la recherche à l’annuaire Veolia, dans une session séparée. Ni la commune ni le code postal ne sont enregistrés dans l’entrée. Les liens renvoyés ne sont jamais suivis : le nom d’hôte doit correspondre à un portail de la liste.
- Les identifiants restent enregistrés dans la configuration de Home Assistant. Le client les envoie uniquement au service d’authentification Amazon Cognito du portail. Les relevés sont demandés au service Veolia associé. Les destinations sont fixes, les certificats HTTPS sont vérifiés et les redirections sont refusées.
- Chaque abonnement dispose de sa propre session sans cookies. Seul le jeton d’accès est réutilisé, uniquement en mémoire, jusqu’à une marge avant son expiration. Un redémarrage ou le déchargement de l’entrée met fin à cette réutilisation. Les jetons d’identité et de renouvellement ne sont pas conservés.
- Chaque synchronisation vérifie l’abonnement et le contrat, même avec une session valide. Si une lecture reçoit un refus HTTP 401, une seule reconnexion est autorisée. La période interrompue est relue uniquement si le même contrat et le même compteur sont retrouvés.
- Si le portail exige une vérification supplémentaire, la connexion s’arrête. Consultez votre espace client. L’intégration ne traite pas les codes de vérification.

Si la connexion échoue, vérifiez l’accès au portail sélectionné et les éventuelles demandes de vérification sur le site. Pour [signaler un problème](https://github.com/damien51/ha-veolia-compteur/issues), indiquez le portail, les versions de Home Assistant et de l’intégration. Masquez vos identifiants, numéros de contrat et de compteur, et toute donnée personnelle.

[Licence MIT](LICENSE)
