[← Retour au README](../README.md)

# Entités, prévisions et alertes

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

## Capteurs désactivés par défaut

Depuis la v1.21.0, ces 13 capteurs sont créés mais désactivés lorsque vous ajoutez un compteur :

- Consommation de la veille du dernier relevé
- Consommation du mois précédent
- Coût estimé de la semaine précédente
- Coût estimé du mois précédent
- Moyenne journalière de l’année
- Moyenne des mois complets
- Moyenne journalière du mois
- Coût mensuel moyen prévisionnel
- Consommation restante estimée du mois
- Consommation restante estimée de l’année
- Écart annuel relatif
- Journées absentes de l’API
- Fiabilité du dernier index

Pour en utiliser un, ouvrez l’appareil dans **Paramètres → Appareils et services → Veolia Compteur**, affichez les entités désactivées, puis activez-le. Les compteurs déjà installés ne changent pas. La carte Veolia Compteur n’utilise aucun de ces capteurs.

## Statistiques avancées

- La veille du dernier relevé et son évolution utilisent deux dates consécutives. Une référence nulle ou absente ne donne pas de pourcentage. Le coût de la semaine précédente exige sept relevés.
- Le cumul annuel, son coût et sa prévision restent inconnus si un total mensuel officiel manque entre le début du contrat dans l’année et le mois en cours. Un mois publié à zéro compte. Les relevés journaliers restent disponibles. Le capteur annuel indique les numéros des mois manquants dans `mois_manquants` (1 pour janvier). Le capteur de cohérence signale les mois manquants, avec un délai pour le mois en cours jusqu’à son premier relevé journalier.
- Les cumuls mensuel et annuel et leurs coûts indiquent leur mois de référence dans `mois_reference` (AAAA-MM). Au changement de mois local, ces valeurs passent à inconnu en attendant la synchronisation du nouveau mois. Le dernier jour publié et sa semaine restent consultables.
- Le mois précédent, son coût et l’année précédente reposent sur les totaux officiels. L’année précédente nécessite douze mois de contrat et de données. L’évolution annuelle compare seulement les mêmes mois terminés disponibles en entier pour les deux années (`mois_compares`), sans créer de statistiques supplémentaires dans Énergie.
- Les quatre records couvrent l’année en cours. Les attributs `date_releve` et `mois` indiquent la première occurrence. Le mois courant et les mois de contrat incomplets sont exclus des records et de la moyenne mensuelle.
- Les moyennes sur 90 jours, du lundi au vendredi et du week-end ignorent les dates manquantes mais comptent les vrais zéros. Les deux dernières couvrent l’année en cours avec le détail par jour (`jour_iso_1_l` pour lundi à `jour_iso_7_l` pour dimanche). La moyenne journalière annuelle utilise les cumuls officiels et les jours calendaires sous contrat jusqu’au relevé.

## Prévisions

Huit capteurs indiquent la moyenne journalière du mois (L/j), les volumes projetés et restants du mois et de l’année (m³), les deux coûts projetés et le coût mensuel moyen (€). Les volumes restants commencent **le lendemain du dernier relevé publié**, même si la publication est en retard. Les prévisions ne sont pas ajoutées aux statistiques du tableau Énergie.

- Mois : le cumul officiel divisé par les jours écoulés sous contrat donne la moyenne utilisée jusqu’à la fin du mois.
- Année : au cumul officiel s’ajoute la moyenne des 30 derniers jours multipliée par les jours restants. Les totaux de tous les mois sous contrat et 30 jours de volumes sont nécessaires (sauf au 31 décembre pour la moyenne glissante).
- Coûts : tarifs applicables à chaque date, changements futurs inclus, et abonnement au prorata des jours sous contrat (365 ou 366 jours). Le coût mensuel moyen est le coût annuel projeté divisé par le nombre de mois sous contrat, mois partiel inclus.

Sans relevé du mois en cours, les prévisions restent inconnues. Sans tarif, seuls les coûts sont inconnus.

## Alertes différées

**Configurer → Surconsommation, fuite et vacances** permet de personnaliser trois capteurs binaires. Par défaut, la surconsommation signale un dépassement de 50 % sur la dernière journée publiée. La suspicion de fuite demande une hausse de plus de 30 % chaque jour pendant trois jours consécutifs. La référence est la moyenne des 30 jours précédant la période surveillée (14 valeurs minimum, moyenne non nulle). Une journée manquante dans la série surveillée donne un résultat inconnu.

Pour les vacances, renseignez les dates incluses et la limite quotidienne (20 L par défaut). Le capteur conserve tout dépassement de la période, même publié après le retour. Effacez les deux dates pour le désactiver. Les dates restent dans les options du compteur. Le capteur expose le seuil et, lorsque la période a commencé à être analysée, le nombre de jours de dépassement. Son état peut donc révéler une absence. Les automatisations qui lisaient les anciens attributs `debut`, `fin`, `dernier_jour_verifie` ou `dernier_depassement` doivent être adaptées. Ces indicateurs utilisent les données différées, ne prouvent pas une fuite et ne déclenchent aucune notification automatique. Pour être prévenu, importez un [modèle de notification](../README.md#notifications).

## Cohérence et fiabilité

Les écarts mensuel et annuel sont la somme des volumes journaliers disponibles moins les totaux Veolia, en litres. Le pourcentage annuel utilise le total officiel comme référence (inconnu si nul). Si un mois entier manque, l’écart annuel reste inconnu. L’alerte signale les écarts même s’ils se compensent, les doublons contradictoires ou les journées manquantes après rapprochement.

Les deux compteurs de jours couvrent l’année en cours depuis le début du contrat au plus tôt, jusqu’au dernier volume connu. « Journées absentes de l’API » détaille les volumes publiés (nombre), conservés et reconstitués, ainsi que les candidats calculés par différence d’index. « Journées manquantes dans l’historique » liste les dates encore sans volume. L’historique correspond aux données fusionnées avant écriture dans Home Assistant.

Seul un jour isolé absent de son mois peut être reconstitué : la différence des index qui l’encadrent, moins le volume de la veille, doit être positive ou nulle et correspondre exactement au solde du mois. Un volume conservé différent n’est jamais remplacé par ce calcul. Une publication ultérieure de Veolia est prioritaire. La fiabilité indique le code brut du dernier index et la répartition des codes sur la période importée, sans supposer leur sens.

## Synchronisation et alerte

Dans **Veolia Compteur → Configurer**, choisissez **3, 6, 12 ou 24 heures**. Les nouveaux abonnements utilisent **24 h** : après la première synchronisation au chargement, la suivante est prévue le lendemain entre 8 h et midi, heure locale. Chaque entrée a un créneau stable calculé localement. Les réglages existants sont conservés, y compris 6 h en l’absence de choix explicite. L’option 1 h reste proposée uniquement tant qu’elle est sélectionnée.

Changer l’intervalle reprogramme les synchronisations sans interroger le portail. **Actualiser les relevés** permet une lecture manuelle, y compris des corrections récentes et des finances activées. Attendez au moins cinq minutes après une synchronisation. Après un échec, les essais automatiques sont progressivement espacés et le bouton respecte le délai de reprise. La prochaine synchronisation affichée est indicative et suppose que l’interrogation automatique reste activée.

Le capteur **Dernière synchronisation réussie** conserve son horodatage pendant une panne. Son attribut `sync_status` indique le résultat du dernier essai (`ok`, `failed` ou `reauth`). Lorsqu’il est disponible, `manual_available_at` indique en UTC à partir de quand réessayer manuellement. Ce délai est distinct de la prochaine synchronisation automatique. En cas de demande de reconnexion, ouvrez la notification de réauthentification dans Home Assistant.

Pendant une panne de Veolia ou une demande de reconnexion, les relevés, les coûts et les alertes gardent leurs dernières valeurs connues, y compris après un redémarrage de Home Assistant. Fiez-vous à leur date de relevé et à `sync_status`. Les totaux du mois et de l’année passent toujours à inconnu au changement de période. Les capteurs de factures et de mensualités, ainsi que la prochaine synchronisation, deviennent indisponibles jusqu’à la reprise. Après un redémarrage pendant la panne, les prévisions utilisent le tarif manuel, même si le tarif automatique est activé.

Au démarrage de Home Assistant, les derniers relevés enregistrés s’affichent tout de suite et la synchronisation se fait en arrière-plan. Jusqu’à la fin de celle-ci, les factures, les mensualités et la prochaine synchronisation sont indisponibles, comme les coûts prévisionnels si le tarif automatique est activé. `sync_status` reste à `ok` tant que ce premier essai n’est pas terminé.

Une synchronisation réussie indique que Home Assistant a récupéré les données disponibles. Elle ne force pas Veolia à publier une nouvelle journée. Affichez **Dernière consommation journalière publiée** avec sa date ou son attribut `date_releve`.

Le capteur **Retard excessif** s’active si l’âge du relevé dépasse le seuil configuré : avec le réglage initial de 4 jours, il s’active à J+5. Il se recalcule à minuit (heure locale) et lors des mises à jour. Pour recevoir une notification, importez le modèle [Relevé en retard](../README.md#notifications).

La semaine commence le lundi. Tant que le premier relevé de la semaine suivante n’est pas publié, la semaine affichée reste celle du dernier relevé. Les évolutions comparent uniquement les jours présents dans les deux périodes. Si le volume de référence est nul ou absent, le pourcentage reste inconnu. Les moyennes incluent les relevés à zéro et excluent les jours sans relevé ; l’attribut `jours_comptabilises` indique le nombre de valeurs disponibles.
