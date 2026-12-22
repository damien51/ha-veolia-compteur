[← Retour au README](../README.md)

# Factures, mensualisation et prix au m³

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

Le capteur **Total des mensualités** expose l’attribut `schedule` (date, montant et état normalisé). L’intégration demande à Recorder d’exclure cet attribut des nouveaux enregistrements. L’échéancier reste visible dans l’état courant. Les capteurs individuels de dates et de montants conservent leur fonctionnement habituel. Seul `paid` confirme un paiement, à partir de la date de l’échéance : Veolia peut l’indiquer en avance, et l’échéance reste alors à venir jusqu’à cette date. Une échéance non confirmée datée d’aujourd’hui ou plus tard est classée à venir ; une date passée ne prouve ni le paiement ni le rejet. Les annulations, rejets et échecs reconnus sont exclus des totaux. La progression divise les paiements confirmés par le total de l’échéancier. Chaque montant est additionné au centime ; la mensualité habituelle est le montant le plus fréquent, uniquement s’il est unique.

Une absence de plan signalée par Veolia est distincte d’une erreur de lecture. En cas d’indisponibilité d’une source financière, ses données restent inconnues sans bloquer l’import des consommations. Les journaux le signalent une fois, jusqu’au retour des données. Une période facturée ou une échéance illisible rend toute sa source indisponible, car un résultat partiel serait trompeur. La [carte Veolia Compteur](https://github.com/damien51/ha-veolia-compteur-card) à partir de la v1.1.0 propose alors un onglet **Finances** pour les abonnements activés.

## Prix au m³ et prévisions automatiques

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
