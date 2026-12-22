[← Retour au README](../README.md)

# Portails, abonnements et diagnostics

## Portails Veolia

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

## Plusieurs compteurs et diagnostics

Si le compte propose plusieurs abonnements exploitables, sélectionnez un numéro, puis répétez **Ajouter une intégration** pour les autres compteurs. Chaque entrée conserve ses propres tarifs, alertes et statistiques. L’ordre des contrats dans le portail ne change pas cette association.

Utilisez **Reconfigurer** pour changer les identifiants du même abonnement. Si ce dernier disparaît du compte, la synchronisation s’arrête au lieu d’importer un autre compteur. Pour un autre contrat, ajoutez une nouvelle entrée.

**Télécharger les diagnostics** fournit la plage et le nombre des relevés, les jours manquants, le nombre de tarifs datés et les échecs de synchronisation (compteur consécutif et type de la dernière erreur). Pour une entrée chargée, la rubrique `authentication` indique le type de vérification et des indicateurs de validation, de nouvelle demande de code, de renouvellement, de proposition de mémorisation de l’appareil et de réauthentification. Le rapport de l’intégration exclut les identifiants, codes, jetons, montants, volumes et dates d’absence.
