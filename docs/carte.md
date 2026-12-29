[← Retour au README](../README.md)

# La carte Veolia Compteur

La carte est livrée avec l’intégration, qui la déclare dans les ressources de vos tableaux de bord et la met à jour avec elle. Après une installation ou une mise à jour, redémarrez Home Assistant puis rechargez votre navigateur. Elle ne nécessite aucune autre carte personnalisée.

![Semaine du dernier relevé comparée à la semaine précédente](images/carte-semaine.png)

*Toutes les captures utilisent des données fictives.*

## Ancienne carte

Jusqu’à la version 1.22.0 de l’intégration, la carte s’installait séparément. Si vous l’aviez fait, Home Assistant affiche un avertissement dans **Paramètres → Système → Réparations**, car l’ancienne copie peut masquer la nouvelle.

1. Mettez d’abord l’intégration à jour et redémarrez Home Assistant.
2. Retirez **Veolia Compteur Card** du Marketplace. Après une installation manuelle, supprimez sa ligne dans **Paramètres → Tableaux de bord → ⋮ → Ressources**, puis le fichier dans `www/`. Si vous utilisiez `frontend.extra_module_url`, retirez-y aussi la ligne.
3. Redémarrez Home Assistant et rechargez le navigateur.

Les cartes de vos tableaux de bord restent en place : le type `custom:veolia-compteur-card` et ses options ne changent pas.

## Configuration

L’éditeur graphique suffit : la carte détecte automatiquement un compteur unique. En YAML, par exemple pour afficher le mois en euros :

```yaml
type: custom:veolia-compteur-card
period: "month"
unit: "€"
```

| Option | Valeurs | Par défaut |
| --- | --- | --- |
| `title` | Texte | Eau / Water |
| `meter` | Identifiant du compteur tel qu’affiché dans l’éditeur, entre guillemets | Automatique si un seul compteur |
| `period` | `day`, `week`, `month`, `year`, `finances` (si activé) | `day` |
| `unit` | `L`, `m³`, `€` | L pour le jour, m³ pour les autres périodes |
| `theme` | `auto`, `light`, `dark`, `home-assistant` (couleurs de votre thème) | `auto` |
| `compact` | `true` ou `false` : vue affichée au départ | `false` |
| `privacy` | Mode discret pour les écrans partagés | `false` |

Avec plusieurs abonnements, ajoutez une carte par compteur et choisissez le numéro correspondant dans chaque éditeur. Les libellés suivent la langue de Home Assistant (français ou anglais).

## Mode discret

Sur une tablette partagée, activez **Mode discret** dans l’éditeur ou ajoutez `privacy: true` à la configuration de la carte. La carte masque les montants, le tarif, l’onglet Finances et l’alerte Vacances. Elle demande uniquement les statistiques de volume. Si vous aviez sélectionné Finances ou l’euro, la carte revient à la consommation ou à une unité de volume.

Ce réglage concerne uniquement cette carte. Les droits Home Assistant, la collecte et les autres vues restent inchangés. Le titre personnalisé, les volumes, l’index et les alertes de fuite et de surconsommation restent visibles.

L’affichage des finances et le bouton d’actualisation nécessitent que Home Assistant permette de rattacher les entités au même appareil. Si le registre est indisponible, les volumes restent consultables lorsque les noms permettent de reconnaître le compteur.

## Aperçu

### Finances

Cet onglet apparaît si vous activez **Factures et mensualisation** dans l’intégration.

![Prochain prélèvement, échéancier, dernière facture et comparaison annuelle](images/carte-finances.png)

Sur téléphone, les panneaux se replient derrière leur chiffre clé :

<img src="images/carte-finances-mobile.png" width="380" alt="Prochain prélèvement, mensualisation et panneaux repliés sur mobile">

### Vue compacte

<img src="images/carte-compact.png" width="380" alt="Carte compacte du mois en cours, avec mini graphique">

### Thème Home Assistant

La carte peut reprendre les couleurs et les arrondis de votre thème : choisissez **Thème Home Assistant** dans **Apparence**.

<img src="images/carte-theme.png" width="380" alt="Carte aux couleurs du thème Home Assistant par défaut">

## Comprendre l’affichage

La carte lit l’unité des capteurs d’eau avant de convertir les volumes en litres ou en m³. Les statistiques journalières Veolia sont déjà en litres. Si une unité de capteur est inconnue, la valeur est remplacée par un tiret.

Au changement de mois, la carte attend les nouveaux cumuls en utilisant le fuseau horaire de Home Assistant. L’onglet Année indique les mois dont le cumul officiel manque. Le graphique continue d’afficher les relevés journaliers disponibles.

- **Jour** : le dernier relevé publié et les sept derniers jours. La goutte représente le pourcentage du seuil de surconsommation.
- **Semaine** : du lundi au dimanche de la semaine du relevé. La ligne pointillée montre la semaine précédente si les données sont disponibles. La goutte compare les deux volumes hebdomadaires.
- **Mois et année** : consommation et coût estimé de la période, avec projection en fin de période. La goutte compare la consommation à la projection, pas à un budget.
- **Finances** : activez **Configurer → Factures et mensualisation** sur l’abonnement concerné. Les dates et montants deviennent visibles aux utilisateurs ayant accès aux entités de la carte. La carte affiche aussi les prix estimés, les moyennes annuelles et leur fiabilité. Sans cette option, elle garde ses quatre onglets de consommation.
- **Périodes passées** : les flèches à côté de la date remontent jour par jour, semaine par semaine, mois par mois ou année par année, jusqu’au premier relevé enregistré dans Home Assistant. **Période actuelle** ramène à la période en cours. Les valeurs passées additionnent les statistiques journalières : elles peuvent différer du total officiel de Veolia, et la carte indique les jours sans relevé. La prévision, l’évolution et le pourcentage de la goutte ne concernent que la période actuelle. Les alertes, l’index et le tarif restent toujours les plus récents.
- **Graphiques de consommation** : les vues Jour et Semaine affichent la valeur de chaque barre. Les vues Jour, Mois et Année donnent la moyenne des barres complètes : le mois en cours et les données partielles n’y comptent pas. Un trait horizontal la montre, sauf quand l’année précédente est affichée. Survolez ou touchez une barre pour lire le détail. Les variations en pourcentage concernent les volumes, même si vous choisissez l’euro.
- **Ouvrir une barre** : dans la vue Année, une barre ouvre son mois. Dans les vues Semaine et Mois, elle ouvre son jour. À la souris, cliquez sur la barre. Au doigt, touchez-la une première fois pour le détail, puis touchez la bulle ou la barre pour l’ouvrir. L’onglet de départ ramène à la période quittée ; un second appui revient à la période actuelle.
- **Année précédente** : dans les vues Mois et Année, la ligne pointillée montre les mêmes jours ou les mêmes mois un an plus tôt, si Home Assistant en a les relevés. Pour le mois en cours, la vue Année compare avec le mois entier de l’année précédente.
- **Seuil de surconsommation** : la ligne rouge en pointillés reprend le seuil calculé par l’intégration, et les jours au-dessus sont en rouge. C’est le seuil du dernier relevé, appliqué à tous les jours affichés : un jour en rouge n’a donc pas forcément déclenché d’alerte à sa date. Il n’apparaît ni en euros, ni dans la vue Année, ni dans les périodes passées. La ligne est masquée si le seuil dépasse le double de la plus haute barre, et dans la vue compacte.
- **Lecture du graphique** — Un trait bleu indique un zéro publié. Un contour orange en pointillés signale une valeur absente dans les statistiques. Les jours après le dernier relevé restent vides. Les hachures orange indiquent des données partielles. En euros, une journée sans volume peut inclure la part fixe seule. Touchez la barre pour le vérifier.
- **Détails du compteur** — Consultez l’index, le tarif, la dernière synchronisation réussie, la prochaine prévue si disponible, les jours manquants de l’année (les cinq dernières dates en aperçu), les moyennes et les records. Touchez une ligne pour ouvrir le capteur. Le graphique utilise les statistiques de Home Assistant, tandis que le nombre annuel de jours manquants vient du contrôle effectué par l’intégration.
- **Actualisation** — Si le compteur annonce un délai, le bouton indique quand réessayer sans relancer le service. Une demande envoyée est distincte d’une synchronisation réussie. Les heures suivent le fuseau de Home Assistant.
- **Alertes** : une fuite suspectée s’affiche en haut de la carte, sur tous les onglets. Les autres alertes sont sous la prévision : surconsommation, vacances, retard et écarts de données. Le relevé peut avoir plusieurs jours de retard. Il ne s’agit pas d’une détection de fuite en temps réel.

### Lire l’onglet Finances

Sur téléphone, la dernière facture, le prix de l’eau et la comparaison annuelle sont repliés derrière leur chiffre clé. Touchez un panneau pour l’ouvrir. Sur grand écran, tout est ouvert au départ.

- **Prochain prélèvement** : le compte à rebours suit le calendrier de Home Assistant. La barre indique la part du montant total dont le paiement est confirmé. Le compteur, lui, indique le nombre d’échéances confirmées.
- **Échéancier** : touchez une pastille pour afficher sa date, son montant et son statut, ou dépliez la liste. Une coche indique un paiement confirmé, le point bleu la prochaine échéance, un cercle vide un prélèvement prévu. Le point d’exclamation indique une absence de confirmation, pas un impayé. Les lignes marquées d’une croix restent consultables mais ne comptent ni dans les totaux ni dans le nombre d’échéances.
- **Facturation** : la dernière facture et le dernier volume facturé peuvent concerner des périodes différentes. La carte reprend uniquement les écarts calculés par l’intégration. Le prix moyen inclut les frais fixes et ne remplace pas le tarif configuré. Un tiret indique une valeur inconnue. Dépliez **Pourquoi ces tirets ?** pour voir les conditions de calcul. Si l’intégration ignore des factures illisibles ou en double (attribut `ignored_invoices`), la carte en affiche le nombre ; les montants qui peuvent en dépendre restent inconnus.
- **Comparaison annuelle** : touchez une barre pour ouvrir le capteur correspondant. Les totaux portent sur les documents disponibles, par date d’émission pour les factures et date de fin de période pour les volumes. Sous les barres, la carte indique le montant ou le volume de référence de l’année précédente pour les seules périodes comparables. Par exemple, 120 € au premier semestre contre 100 € au premier semestre précédent donnent +20 %, même avec un total de 250 € pour toute l’année précédente. Si les périodes ne correspondent pas, les totaux restent visibles sans pourcentage.
- **Prix de l’eau et prévisions** : ce panneau reprend la fiabilité du dernier prix facturé, les deux prix TTC estimés et la source du tarif prévisionnel. **Prix moyen TTC estimé** inclut l’abonnement ; **Prix estimé hors abonnement** retire la part fixe configurée. Ce sont des estimations, pas des tarifs contractuels. Un tiret remplace une valeur indisponible.
- **Fiabilité et motif** : les badges **Confirmé**, **Estimé**, **Estimation globale** ou **Indisponible** reprennent les attributs des capteurs. Pour le dernier prix, le badge distingue un rapprochement par les dates de facturation, une estimation selon la date d’émission ou le motif d’indisponibilité. Le motif est aussi affiché sous une moyenne annuelle ou une évolution qui en expose un. Touchez une ligne pour ouvrir le capteur correspondant.
- **Moyennes annuelles et évolution** : le panneau Comparaison annuelle complète les totaux par les prix moyens TTC des périodes terminées pour chacune des deux années, puis par leur évolution. Une **Estimation globale** utilise les totaux calendaires. Dans ce cas, l’évolution du prix est masquée, faute de correspondance vérifiée entre factures et volumes. Les évolutions de prix sont affichées avec une flèche et deux décimales.
- **Tarif des prévisions dès demain** : la ligne indique si les prévisions utilisent le tarif manuel ou automatique, ou pourquoi elles reviennent au tarif manuel. La carte ne modifie jamais ce réglage.

### Vue compacte et sections repliables

Le bouton à côté de l’actualisation passe de la vue complète à la vue compacte, et inversement. La vue compacte garde la période, l’unité, les valeurs et un mini graphique. Elle masque la goutte, la prévision et les détails du compteur, et n’affiche que les alertes actives. Dans Finances, elle résume les prélèvements et la dernière facture.

Quand la carte devient moins haute en bas d’une page, elle garde sa place grâce à un espace vide en dessous, pour que la page ne se décale pas. Cet espace disparaît quand vous remontez.

Dans la vue complète, touchez le titre d’une section pour la replier ou la rouvrir.

La carte retient la vue et les sections repliées dans le navigateur utilisé : chaque appareil garde ses choix. Si vous modifiez la configuration de la carte, elle repart de ses réglages. L’option `compact` fixe la vue de départ.

## Dépannage

| Symptôme | À vérifier |
| --- | --- |
| `Custom element doesn't exist` | Redémarrez Home Assistant après l’installation, puis rechargez le navigateur sans le cache. Le type est `custom:veolia-compteur-card`, sans préfixe `ha-`. |
| La carte n’a pas changé après une mise à jour | Rechargez le navigateur sans le cache et retirez l’[ancienne carte](#ancienne-carte) si elle est encore installée. |
| Compteur absent | Vérifiez que l’intégration est chargée et que les entités du compteur sont activées. |
| Graphique vide | Vérifiez Recorder et les statistiques externes `veolia_compteur:eau_<abonnement>` et `veolia_compteur:cout_<abonnement>`. |
| Coût inconnu | Configurez le tarif dans l’intégration et vérifiez les données disponibles sur la période. |
| Écart entre graphique et total | L’histogramme utilise les statistiques journalières de Home Assistant. Les totaux officiels Veolia peuvent être corrigés ou publiés à un autre moment. |

Le bouton d’actualisation demande une synchronisation à l’intégration. Il ne force pas la publication d’un nouveau relevé par Veolia.

Si vos ressources sont déclarées en YAML (`resource_mode: yaml`), l’intégration ne modifie pas votre fichier : elle charge la carte avec l’interface de Home Assistant.
