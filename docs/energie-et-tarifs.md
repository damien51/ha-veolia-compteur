[← Retour au README](../README.md)

# Tableau Énergie et tarifs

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

## Historique des tarifs

Le tarif déjà configuré devient le tarif de base. Pour une évolution, choisissez **Ajouter un tarif daté** dans **Configurer**. La date d’effet est incluse. Le prix et l’abonnement sont préremplis avec les valeurs applicables à cette date. Chaque période conserve ses deux montants jusqu’à la suivante. Le capteur de prix bascule à minuit local, indépendamment du retard de publication.

Dans **Consulter ou modifier l’historique**, sélectionnez une période pour corriger ses montants, déplacer sa date ou confirmer sa suppression. Le tarif précédent reprend alors effet. **Le recalcul des statistiques de coût couvre au maximum 12 mois calendaires**, mois courant inclus, sans redémarrage. Les statistiques antérieures sont conservées.

Pour un mois à prix variable, le coût mensuel et le coût annuel utilisent les volumes de chaque jour. Si les jours sont incomplets ou leur somme diffère du total officiel de ce mois, ces coûts et leurs projections restent inconnus. Les statistiques Énergie continuent de valoriser les volumes journaliers disponibles. Les tranches tarifaires ne sont pas prises en charge.
