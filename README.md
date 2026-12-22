<img src="custom_components/veolia_compteur/brand/icon.png" width="80" alt="">

# Veolia Compteur pour Home Assistant

[![Ajouter Veolia Compteur au Marketplace](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/marketplace_repository/?owner=damien51&repository=ha-veolia-compteur&category=integration)

Suivez votre consommation d’eau, comparez les mêmes jours d’une période à l’autre et estimez vos dépenses. Les volumes sont enregistrés **à la date indiquée par Veolia**, même s’ils sont publiés plusieurs jours plus tard.

Intégration communautaire indépendante de Veolia, en lecture seule. Interface en français et en anglais. Une [carte compagnon](#la-carte-compagnon) affiche les relevés dans vos tableaux de bord. [English summary](#english-summary)

![Trente jours de consommation dans le tableau Énergie](docs/images/energie.png)

*Toutes les captures utilisent des données fictives.*

> **Vous utilisez l’un des [13 portails régionaux](#portails-veolia) ?** [Indiquez-nous ce qui fonctionne ou bloque](https://github.com/damien51/ha-veolia-compteur/issues/1). Un retour positif est tout aussi utile. Le fil est public : ne partagez ni données personnelles, ni relevés, ni montants.

## Avant de commencer

- **Home Assistant 2026.12 ou ultérieur**, avec [Recorder](https://www.home-assistant.io/integrations/recorder/) activé (configuration par défaut).
- Un compte sur l’un des [portails proposés](#portails-veolia) et un compteur télérelevé. Vérifiez que votre espace client affiche des consommations **par jour**. Les volumes facturés seuls ne suffisent pas.

## Installation

1. Dans Home Assistant, ouvrez **Paramètres → Marketplace → Ajouter depuis un lien**. Connectez GitHub si demandé.
2. Collez l’adresse suivante et choisissez **Intégration** si le type est demandé :

   ```text
   https://github.com/damien51/ha-veolia-compteur
   ```

3. Ouvrez **Veolia Compteur**, installez la dernière version, puis redémarrez Home Assistant.
4. **Après le redémarrage**, cliquez sur le bouton ci-dessous ou recherchez **Veolia Compteur** dans **Paramètres → Appareils et services → Ajouter une intégration**.

   [![Configurer Veolia Compteur dans Home Assistant](https://my.home-assistant.io/badges/config_flow_start.svg)](https://my.home-assistant.io/redirect/config_flow_start/?domain=veolia_compteur)

5. Choisissez votre portail, ou cherchez-le par commune, puis saisissez les identifiants de votre espace client. Si Veolia demande un code de vérification, saisissez celui reçu par e-mail ou SMS, ou fourni par votre application d’authentification.

<img src="docs/images/connexion.png" width="450" alt="Formulaire de connexion avec une explication sous chaque champ">

Pour un autre abonnement, répétez **Ajouter une intégration**.

<details>
<summary>Installation manuelle</summary>

Téléchargez [veolia_compteur.zip](https://github.com/damien51/ha-veolia-compteur/releases/latest/download/veolia_compteur.zip) sur la [page des versions](https://github.com/damien51/ha-veolia-compteur/releases/latest). Décompressez l’archive et copiez le dossier `veolia_compteur` dans `custom_components` de votre dossier de configuration. Le chemin doit être `custom_components/veolia_compteur/manifest.json`, sans dossier intermédiaire. Redémarrez Home Assistant, puis suivez les étapes 4 et 5.

</details>

### Portails Veolia

Veolia France (`eau.veolia.fr`) et 13 portails régionaux : Atlantic’Eau, BRIVAL – Ouest Briard, C Mon O, Calléo, Eau de Toulouse Métropole, Eau du Coquelicot, Eaux de Dinan, Nantes Métropole, Odici, Perpignan Méditerranée, So’Bass, Valyo et Vendée Eau (secteurs gérés par Veolia). La connexion et la télérelève restent à confirmer selon les contrats régionaux. [Adresses des portails et détails](docs/portails.md)

## La carte compagnon

**[Veolia Compteur Card](https://github.com/damien51/ha-veolia-compteur-card)** affiche vos relevés dans vos tableaux de bord : jour, semaine, mois, année et factures, en litres, en m³ ou en euros. Des flèches permettent de revenir sur les périodes passées. Elle est facultative et s’installe séparément, après l’intégration.

![Carte affichant le coût de chaque jour du mois de novembre](docs/images/carte-mois-passe.png)

<img src="docs/images/carte-jour.png" width="320" alt="Carte sur mobile, thème sombre, avec la dernière journée publiée">

[![Installer la carte depuis le Marketplace](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/marketplace_repository/?owner=damien51&repository=ha-veolia-compteur-card&category=plugin) [Installation et réglages de la carte](https://github.com/damien51/ha-veolia-compteur-card#readme)

## Réglages

Ouvrez **Paramètres → Appareils et services → Veolia Compteur → Configurer**.

<img src="docs/images/reglages.png" width="450" alt="Réglages de la synchronisation et du tarif avec une explication sous chaque champ">

- **Synchronisation et tarif de base** : indiquez le prix TTC du m³ et l’abonnement annuel pour obtenir les coûts. Sans prix, les coûts restent inconnus.
- **Ajouter un tarif daté** : à utiliser lorsque le prix change, pour conserver les coûts passés. [Historique des tarifs](docs/energie-et-tarifs.md#historique-des-tarifs)
- **Surconsommation, fuite et vacances** : personnalisez les seuils des alertes. [Fonctionnement des alertes](docs/entites.md#alertes-différées)
- **Factures et mensualisation** : facultatif, désactivé par défaut. [Factures et prix au m³](docs/factures.md)

## Ce que vous obtenez

![Page de l’appareil avec ses capteurs](docs/images/appareil.png)

L’intégration crée 55 entités de base : index, consommations par jour, semaine, mois et année, comparaisons, moyennes, coûts estimés, prévisions et alertes. L’option Factures et mensualisation en ajoute 33. [Liste et calculs détaillés](docs/entites.md)

Les relevés ne sont pas en temps réel : Veolia les publie souvent avec quelques jours de retard. Pendant une panne de Veolia, les relevés, les coûts et les alertes gardent leurs dernières valeurs connues, même après un redémarrage de Home Assistant.

### Tableau de bord Énergie

Dans **Paramètres → Tableaux de bord → Énergie → Consommation d’eau**, ajoutez une source :

1. **Consommation d’eau** : **Veolia Compteur … — Consommation d’eau**. N’ajoutez pas aussi l’index du même compteur.
2. **Débit d’eau** : laissez ce champ vide.
3. **Suivi des coûts** : choisissez les coûts totaux, puis **Veolia Compteur … — Coût de l’eau**. Cette statistique existe une fois le prix au m³ renseigné.

[Historique importé, corrections et calcul des coûts](docs/energie-et-tarifs.md)

### Exemple d’automatisation

L’intégration n’envoie aucune notification d’elle-même. Cet exemple affiche une notification dans Home Assistant en cas de suspicion de fuite ou de relevé en retard. Remplacez les deux entités par celles de votre compteur.

```yaml
alias: Alerte compteur d’eau
triggers:
  - trigger: state
    entity_id:
      - binary_sensor.veolia_compteur_90001_suspicion_de_fuite
      - binary_sensor.veolia_compteur_90001_retard_excessif
    from: "off"
    to: "on"
actions:
  - action: notify.persistent_notification
    data:
      title: Compteur d’eau
      message: "{{ trigger.to_state.name }}"
```

Ces alertes reposent sur des relevés différés. Elles ne prouvent pas une fuite et ne remplacent pas un détecteur.

## Désinstallation

1. Dans **Paramètres → Appareils et services → Veolia Compteur**, ouvrez le menu de chaque abonnement et choisissez **Supprimer**. Les identifiants et les derniers relevés enregistrés par l’intégration sont effacés de la configuration.
2. Retirez **Veolia Compteur** du Marketplace, ou supprimez le dossier `custom_components/veolia_compteur` après une installation manuelle.
3. Redémarrez Home Assistant.

L’historique déjà enregistré par Recorder et vos sauvegardes ne sont pas effacés. Si vous utilisiez le tableau Énergie, retirez-y aussi la source d’eau.

## Aide et confidentialité

Vos identifiants restent dans la configuration de Home Assistant et ne sont envoyés qu’au service de connexion du portail Veolia. [Détails sur les données, la connexion et les limites connues](docs/confidentialite.md)

Si la connexion échoue, vérifiez l’accès au portail sélectionné et les éventuelles demandes de vérification sur le site. Pour [signaler un problème](https://github.com/damien51/ha-veolia-compteur/issues), indiquez le portail, les versions de Home Assistant et de l’intégration. Masquez vos identifiants, numéros de contrat et de compteur, y compris dans les noms d’entités et de statistiques, ainsi que toute donnée personnelle.

## English summary

Veolia Compteur brings the daily water readings of French Veolia customer portals into Home Assistant: consumption, comparisons, estimated costs, forecasts, delayed alerts and the Energy dashboard. It is an independent, read-only community integration, available in English and French.

You need Home Assistant 2026.12 or later and a remotely read meter with **daily** readings in your Veolia account. In **Settings → Marketplace**, add `https://github.com/damien51/ha-veolia-compteur` from its link, install it, restart, then add **Veolia Compteur** in **Settings → Devices & services**. Each field is explained in the setup forms. The optional [companion card](https://github.com/damien51/ha-veolia-compteur-card) shows the readings on your dashboards. To remove it, delete its entries there, remove it from the Marketplace and restart.

[Licence MIT](LICENSE)
