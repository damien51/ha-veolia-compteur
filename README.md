<img src="custom_components/veolia_compteur/brand/icon.png" width="80" alt="">

# Veolia Compteur pour Home Assistant

[![Ajouter Veolia Compteur au Marketplace](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/marketplace_repository/?owner=damien51&repository=ha-veolia-compteur&category=integration)

Suivez votre consommation d’eau, comparez les mêmes jours d’une période à l’autre et estimez vos dépenses. Les volumes sont enregistrés **à la date indiquée par Veolia**, même si leur publication intervient plusieurs jours plus tard.

Intégration communautaire indépendante de Veolia, en lecture seule. Interface en français et en anglais.

> **Vous utilisez l’un des [13 portails régionaux](#portails-veolia) ?** [Indiquez-nous ce qui fonctionne ou bloque](https://github.com/damien51/ha-veolia-compteur/issues/1) : sélection du portail, connexion et relevés journaliers. Un retour positif est tout aussi utile. Le fil est public : ne partagez ni données personnelles, ni relevés, ni montants.

## Avant de commencer

- **Home Assistant 2026.12 ou ultérieur**, avec [Recorder](https://www.home-assistant.io/integrations/recorder/) activé (configuration par défaut).
- Un compte sur l’un des [portails proposés](#portails-veolia) et un compteur télérelevé. Vérifiez que vous voyez des consommations **par jour** dans votre espace client. Les volumes facturés seuls ne suffisent pas.
- Ajoutez une entrée par abonnement. Si Veolia demande un code de vérification, saisissez dans Home Assistant celui reçu pour cette connexion par e-mail ou SMS, ou fourni par votre application d’authentification.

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

**Télécharger les diagnostics** fournit la plage et le nombre des relevés, les jours manquants, le nombre de tarifs datés et les échecs de synchronisation (compteur consécutif et type de la dernière erreur). Pour une entrée chargée, la rubrique `authentication` indique le type de vérification et des indicateurs de validation, de nouvelle demande de code, de renouvellement, de proposition de mémorisation de l’appareil et de réauthentification. Le rapport de l’intégration exclut les identifiants, codes, jetons, montants, volumes et dates d’absence.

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
- Le cumul annuel, son coût et sa prévision restent inconnus si un total mensuel officiel manque entre le début du contrat dans l’année et le mois en cours. Un mois publié à zéro compte. Les relevés journaliers restent disponibles. Le capteur annuel indique les numéros des mois manquants dans `mois_manquants` (1 pour janvier). Le capteur de cohérence signale les mois manquants, avec un délai pour le mois en cours jusqu’à son premier relevé journalier.
- Les cumuls mensuel et annuel et leurs coûts indiquent leur mois de référence dans `mois_reference` (AAAA-MM). Au changement de mois local, ces valeurs passent à inconnu en attendant la synchronisation du nouveau mois. Le dernier jour publié et sa semaine restent consultables.
- Le mois précédent, son coût et l’année précédente reposent sur les totaux officiels. L’année précédente nécessite douze mois de contrat et de données. L’évolution annuelle compare seulement les mêmes mois terminés disponibles en entier pour les deux années (`mois_compares`), sans créer de statistiques supplémentaires dans Énergie.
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

Pour les vacances, renseignez les dates incluses et la limite quotidienne (20 L par défaut). Le capteur conserve tout dépassement de la période, même publié après le retour. Effacez les deux dates pour le désactiver. Les dates restent dans les options du compteur. Le capteur expose le seuil et, lorsque la période a commencé à être analysée, le nombre de jours de dépassement. Son état peut donc révéler une absence. Les automatisations qui lisaient les anciens attributs `debut`, `fin`, `dernier_jour_verifie` ou `dernier_depassement` doivent être adaptées. Ces indicateurs utilisent les données différées, ne prouvent pas une fuite et ne déclenchent aucune notification automatique.

### Cohérence et fiabilité (1.7.3)

Les écarts mensuel et annuel sont la somme des volumes journaliers disponibles moins les totaux Veolia, en litres. Le pourcentage annuel utilise le total officiel comme référence (inconnu si nul). Si un mois entier manque, l’écart annuel reste inconnu. L’alerte signale les écarts même s’ils se compensent, les doublons contradictoires ou les journées manquantes après rapprochement.

Les deux compteurs de jours couvrent l’année en cours depuis le début du contrat au plus tôt, jusqu’au dernier volume connu. « Journées absentes de l’API » détaille les volumes publiés (nombre), conservés et reconstitués, ainsi que les candidats calculés par différence d’index. « Journées manquantes dans l’historique » liste les dates encore sans volume. L’historique correspond aux données fusionnées avant écriture dans Home Assistant.

Seul un jour isolé absent de son mois peut être reconstitué : la différence des index qui l’encadrent, moins le volume de la veille, doit être positive ou nulle et correspondre exactement au solde du mois. Un volume conservé différent n’est jamais remplacé par ce calcul. Une publication ultérieure de Veolia est prioritaire. La fiabilité indique le code brut du dernier index et la répartition des codes sur la période importée, sans supposer leur sens.

### Synchronisation et alerte

Dans **Veolia Compteur → Configurer**, choisissez **3, 6, 12 ou 24 heures**. Les nouveaux abonnements utilisent **24 h** : après la première synchronisation au chargement, la suivante est prévue le lendemain entre 8 h et midi, heure locale. Chaque entrée a un créneau stable calculé localement. Les réglages existants sont conservés, y compris 6 h en l’absence de choix explicite. L’option 1 h reste proposée uniquement tant qu’elle est sélectionnée.

Changer l’intervalle reprogramme les synchronisations sans interroger le portail. **Actualiser les relevés** permet une lecture manuelle, y compris des corrections récentes et des finances activées. Attendez au moins cinq minutes après une synchronisation. Après un échec, les essais automatiques sont progressivement espacés et le bouton respecte le délai de reprise. La prochaine synchronisation affichée est indicative et suppose que l’interrogation automatique reste activée.

Le capteur **Dernière synchronisation réussie** conserve son horodatage pendant une panne. Son attribut `sync_status` indique le résultat du dernier essai (`ok`, `failed` ou `reauth`). Lorsqu’il est disponible, `manual_available_at` indique en UTC à partir de quand réessayer manuellement. Ce délai est distinct de la prochaine synchronisation automatique. En cas de demande de reconnexion, ouvrez la notification de réauthentification dans Home Assistant.

Pendant une panne de Veolia ou une demande de reconnexion, les relevés, les coûts et les alertes gardent leurs dernières valeurs connues, y compris après un redémarrage de Home Assistant. Fiez-vous à leur date de relevé et à `sync_status`. Les totaux du mois et de l’année passent toujours à inconnu au changement de période. Les capteurs de factures et de mensualités, ainsi que la prochaine synchronisation, deviennent indisponibles jusqu’à la reprise. Après un redémarrage pendant la panne, les prévisions utilisent le tarif manuel, même si le tarif automatique est activé.

Une synchronisation réussie indique que Home Assistant a récupéré les données disponibles. Elle ne force pas Veolia à publier une nouvelle journée. Affichez **Dernière consommation journalière publiée** avec sa date ou son attribut `date_releve`.

Le capteur **Retard excessif** s’active si l’âge du relevé dépasse le seuil configuré : avec le réglage initial de 4 jours, il s’active à J+5. Il se recalcule à minuit (heure locale) et lors des mises à jour. Pour recevoir une notification, utilisez le passage de ce capteur à l’état « Problème » comme déclencheur d’une automatisation.

La semaine commence le lundi. Tant que le premier relevé de la semaine suivante n’est pas publié, la semaine affichée reste celle du dernier relevé. Les évolutions comparent uniquement les jours présents dans les deux périodes. Si le volume de référence est nul ou absent, le pourcentage reste inconnu. Les moyennes incluent les relevés à zéro et excluent les jours sans relevé ; l’attribut `jours_comptabilises` indique le nombre de valeurs disponibles.

## Factures et mensualisation (option, v1.15.0)

Dans **Paramètres → Appareils et services → Veolia Compteur → Configurer → Factures et mensualisation**, activez les finances pour le compteur choisi. Le changement recharge cet abonnement. L’option est désactivée par défaut, y compris lors d’une mise à jour. Tant qu’elle est désactivée, aucune des trois lectures supplémentaires n’est effectuée.

L’option ajoute **32 capteurs et un capteur binaire**. Home Assistant peut enregistrer leurs valeurs et attributs dans Recorder. Les utilisateurs ayant accès aux entités peuvent consulter les dates et les montants. La désactivation arrête l’import, sans effacer l’historique déjà enregistré. Aucun PDF ni lien de téléchargement n’est importé.

| Groupe | Informations |
| --- | --- |
| Factures d’eau | Montant TTC et date de la dernière facture, montants de cette année et de l’année précédente |
| Volumes facturés | Dernier volume, index et dates de période, volumes de cette année et de l’année précédente |
| Comparaisons | Relevés moins volume facturé (m³), prix moyen TTC (€/m³), facture moins estimation (€) |
| Prix au m³ | Estimations avec et sans abonnement, fiabilité, moyennes des deux années, évolution et origine du tarif des prévisions |
| Mensualités | Échéances à venir (oui/non), montant habituel, dates et montants de la prochaine échéance et du dernier paiement confirmé |
| Échéancier | Nombre et montant total des échéances, nombre et montant à venir, total payé confirmé, progression financière et date de fin |

Les montants annuels regroupent les factures d’eau disponibles (`CFAEAU`) par **année d’émission** ; les volumes sont regroupés par **année de fin de période**, sans prorata. Les archives peuvent être partielles. Une facture n’est pas un paiement et son solde ne sert pas à déduire un impayé. Si plusieurs factures ont la même dernière date, le montant de la dernière reste inconnu.

Une facture d’eau illisible, présente en double sans référence distincte ou publiée en versions contradictoires est ignorée sans masquer les autres. Les résultats qui peuvent en dépendre restent inconnus : montant de son année d’émission, prix moyens et évolutions concernés, dernière facture, rapprochement et tarif automatique des prévisions. Si sa date d’émission est illisible, tous ces résultats sont concernés. L’attribut `ignored_invoices` du capteur **Montant facturé cette année** (`invoiced_year`) indique le nombre de factures ignorées, uniquement s’il y en a. Un avertissement sans donnée personnelle est ajouté aux journaux lorsque ce nombre change.

La comparaison des montants et des volumes se fait séparément. Chaque période de l’année en cours doit correspondre, dans l’ordre, à une période de l’année précédente, en partant de la première. Les dates de début, de fin et la durée peuvent différer de sept jours au maximum. Un décalage ou un rapprochement par date d’émission rend la comparaison estimée. Les périodes supplémentaires en fin d’année précédente restent dans les totaux affichés et sont exclues de la référence. Une date manquante sans rapprochement possible, un chevauchement, un avoir ou une référence nulle empêche le calcul de l’évolution.

Les capteurs `invoiced_year` et `billed_year` indiquent la fiabilité (`reliability`). Lorsque la comparaison est possible, ils précisent l’année de référence (`reference_year`), la somme comparable (`reference_total`, en euros ou en m³) et le nombre de périodes (`periods`). Par exemple, si le premier semestre coûte 120 € cette année et 100 € l’an dernier, l’évolution est de +20 %, même si les factures de toute l’année dernière atteignaient 250 €.

Le calcul des écarts de volume exige tous les relevés journaliers de la période, du jour de l’index initial inclus au jour de l’index final exclu. L’écart en euros nécessite aussi une facture rapprochée par dates et un tarif ; il tient compte des tarifs datés et du prorata de l’abonnement.

Le capteur **Total des mensualités** expose l’attribut `schedule` (date, montant et état normalisé). L’intégration demande à Recorder d’exclure cet attribut des nouveaux enregistrements. L’échéancier reste visible dans l’état courant. Les capteurs individuels de dates et de montants conservent leur fonctionnement habituel. Seul `paid` confirme un paiement. Une échéance non confirmée datée d’aujourd’hui ou plus tard est classée à venir ; une date passée ne prouve ni le paiement ni le rejet. Les annulations, rejets et échecs reconnus sont exclus des totaux. La progression divise les paiements confirmés par le total de l’échéancier. Chaque montant est additionné au centime ; la mensualité habituelle est le montant le plus fréquent, uniquement s’il est unique.

Une absence de plan signalée par Veolia est distincte d’une erreur de lecture. En cas d’indisponibilité d’une source financière, ses données restent inconnues sans bloquer l’import des consommations. Les journaux le signalent une fois, jusqu’au retour des données. Une période facturée ou une échéance illisible rend toute sa source indisponible, car un résultat partiel serait trompeur. La [carte Veolia Compteur](https://github.com/damien51/ha-veolia-compteur-card) à partir de la v1.1.0 propose alors un onglet **Finances** pour les abonnements activés.

### Prix au m³ et prévisions automatiques (1.17.0)

Consultez **Fiabilité du prix facturé** sur l’appareil du compteur. Un jour de consommation manquant peut empêcher la comparaison des relevés sans empêcher le calcul du prix au m³ : le diviseur est le volume **facturé**.

- **Confirmé** : une seule facture d’eau correspond explicitement au début et à la fin de la dernière période. **Prix moyen facturé TTC** divise son montant TTC par le volume facturé, abonnement compris.
- **Estimé** : si les dates de la facture sont incomplètes, une émission du jour de fin de période jusqu’à sept jours après peut servir d’indice. Il faut une seule correspondance possible et aucune date contradictoire. Le résultat apparaît dans **Prix moyen TTC estimé, abonnement inclus**. Il peut contribuer aux moyennes annuelles mais ne sert pas au calcul de l’écart en euros entre facture et estimation.
- **Indisponible** : le capteur précise le motif, par exemple un avoir, un volume nul, des dates incompatibles ou plusieurs documents possibles. Les paiements et mensualités ne remplacent jamais le montant de la facture.

Les moyennes annuelles privilégient la somme des montants divisée par la somme des volumes des mêmes périodes, classées par année de fin. Par exemple, une facture du 3 janvier 2026 associée à une clôture du 31 décembre 2025 entre dans la moyenne rapprochée de 2025. Les totaux de factures restent classés par année d’émission.

Ouvrez chaque capteur de moyenne ou d’évolution pour consulter l’attribut **Fiabilité** (`reliability`).

- **Confirmé** : chaque facture correspond aux deux dates de sa période.
- **Estimé** : au moins un rapprochement utilise la fenêtre de sept jours.
- **Estimation globale** (`global_estimate`) : si une correspondance manque, le calcul de secours divise le montant TTC des factures d’eau émises dans l’année par le volume facturé des périodes terminées dans cette année. Les attributs indiquent le nombre de factures et de périodes. Les archives peuvent être partielles ou couvrir des périodes différentes : cet indicateur peut alors s’écarter sensiblement du prix réel. Il ne sert jamais à déterminer le tarif des prévisions.
- **Indisponible** : les totaux nécessaires manquent, une correspondance est ambiguë ou les données sont inutilisables (avoir, montant ou volume nul, dates incohérentes).

L’évolution compare les moyennes non arrondies. Pour deux moyennes rapprochées, il faut le même nombre de périodes, avec leurs deux dates connues. À un an d’intervalle, chaque début, chaque fin et chaque durée peuvent différer de sept jours au maximum. Un décalage calendaire ou une moyenne estimée rend l’évolution **estimée**. Au-delà de la tolérance, les moyennes restent consultables séparément.

Si une moyenne utilise le calcul de secours, les prix moyens restent disponibles séparément. L’évolution du prix reste inconnue, car les totaux calendaires ne garantissent pas la correspondance des factures et des volumes.

**Prix TTC estimé hors abonnement** retire la part fixe configurée, calculée jour par jour sur la période selon les tarifs datés et les années bissextiles, puis divise le solde par le volume facturé. Il s’agit d’une estimation, pas d’un tarif contractuel. Renseignez l’abonnement annuel dans les réglages (0 si aucun).

**Configurer → Factures et mensualisation → Utiliser le tarif automatique pour les prévisions uniquement** est désactivé par défaut et nécessite les finances et un tarif de base. Si vous l’activez, les prévisions de coût du mois, de l’année et de la moyenne mensuelle utilisent le prix estimé hors abonnement **à partir de demain**, y compris en cas de rapprochement estimé. La part fixe reste comptée une seule fois. Le tarif manuel s’applique jusqu’à aujourd’hui inclus, même si les derniers relevés ne sont pas encore publiés.

**Tarif des prévisions à partir de demain** indique la source ou le motif du retour au tarif manuel : rapprochement impossible, prix inexploitable, période terminée depuis plus de 366 jours ou changement tarifaire daté depuis le début de la période. Un tarif futur saisi prend la priorité à sa date d’effet. L’option ne modifie ni les tarifs enregistrés, ni les coûts passés, ni les statistiques Énergie. Désactiver les finances désactive aussi le tarif automatique.

## Tableau de bord Énergie

Au chargement, l’intégration relit jusqu’à 12 mois de relevés quotidiens. Ensuite, elle actualise le mois en cours à chaque synchronisation. Tant que l’entrée reste chargée, les corrections des 35 derniers jours et les finances facultatives sont consultées automatiquement une fois par jour local. Les totaux mensuels de l’année précédente sont consultés tous les sept jours et au changement d’année. Minuit, heure locale, sert à classer les volumes journaliers en litres et ne représente pas l’heure physique du relevé.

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

La mise à jour ne supprime aucune donnée déjà enregistrée dans Recorder ou dans vos sauvegardes. Avant de partager une capture ou un export, masquez aussi le numéro d’abonnement dans les noms d’entités et les identifiants de statistiques.

Depuis la v1.14.0, l’intégration utilise son propre client de lecture du portail national, avec `aiohttp` fourni par Home Assistant. Merci à [Jezza34000 pour veolia-api](https://github.com/Jezza34000/veolia-api), la bibliothèque utilisée jusqu’à la v1.13.0. Une évolution du portail peut interrompre la connexion.

- La recherche facultative transmet uniquement le texte de la recherche à l’annuaire Veolia, dans une session séparée. Ni la commune ni le code postal ne sont enregistrés dans l’entrée. Les liens renvoyés ne sont jamais suivis : le nom d’hôte doit correspondre à un portail de la liste.
- Les identifiants restent enregistrés dans la configuration de Home Assistant. Le client les envoie uniquement au service d’authentification Amazon Cognito du portail. Les relevés sont demandés au service Veolia associé. Les destinations sont fixes, les certificats HTTPS sont vérifiés et les redirections sont refusées.
- Chaque abonnement dispose de sa propre session sans cookies. Les jetons d’accès et de renouvellement restent uniquement en mémoire. Si le portail fournit un jeton de renouvellement, l’intégration tente de l’utiliser avant de renvoyer les identifiants. Un délai réseau ou une limitation de débit ne déclenche pas de tentative de secours par mot de passe. Un redémarrage peut nécessiter un nouveau code. L’intégration ne mémorise ni appareil ni jeton d’identité.
- Pour les afficher après un redémarrage, les derniers relevés (volumes, index, dates et date de début du contrat) sont enregistrés dans le dossier `.storage` de Home Assistant, sans identifiant, numéro d’abonnement ni facture. Ce fichier est inclus dans vos sauvegardes et supprimé avec l’entrée du compteur.
- Chaque synchronisation vérifie l’abonnement et le contrat, même avec une session valide. Si une lecture reçoit un refus HTTP 401, une seule reconnexion est autorisée. La période interrompue est relue uniquement si le même contrat et le même compteur sont retrouvés.
- Si une vérification est demandée pendant une synchronisation, les essais automatiques sont suspendus. Ouvrez la demande de réauthentification de Home Assistant. Vérifiez aussi vos courriers indésirables, même si le service signale un SMS. Le code n’est pas enregistré. Après trois refus ou si la session expire (au plus 15 minutes), reconnectez-vous. Les méthodes non prises en charge sont signalées.
- **Vérification supplémentaire et limites connues** : les parcours sont testés avec des réponses simulées. L’acceptation d’un code reçu par e-mail pour un défi déclaré SMS, la durée de renouvellement et la fréquence des nouvelles vérifications restent à confirmer selon le portail. Ne partagez jamais de code ni de réponse d’authentification dans une issue.

Si la connexion échoue, vérifiez l’accès au portail sélectionné et les éventuelles demandes de vérification sur le site. Pour [signaler un problème](https://github.com/damien51/ha-veolia-compteur/issues), indiquez le portail, les versions de Home Assistant et de l’intégration. Masquez vos identifiants, numéros de contrat et de compteur, et toute donnée personnelle.

[Licence MIT](LICENSE)
