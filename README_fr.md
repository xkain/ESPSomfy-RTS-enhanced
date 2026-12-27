<p align="center">
  <img src="images/banner.png" alt="ESPSomfy-RTS Enhanced — intégration Home Assistant" width="100%">
</p>

<!-- ha-marketplace:exclude-start -->
<p align="center">
  <a href="https://github.com/xkain/ESPSomfy-RTS-enhanced/releases"><img src="https://img.shields.io/github/release/xkain/ESPSomfy-RTS-enhanced.svg?style=for-the-badge" alt="GitHub Release"></a>
  <a href="https://github.com/xkain/ESPSomfy-RTS-enhanced/commits/main"><img src="https://img.shields.io/github/last-commit/xkain/ESPSomfy-RTS-enhanced?style=for-the-badge" alt="GitHub Activity"></a>
  <a href="LICENSE"><img src="https://img.shields.io/github/license/xkain/ESPSomfy-RTS-enhanced.svg?style=for-the-badge" alt="Licence"></a>
  <a href="https://github.com/xkain"><img src="https://img.shields.io/badge/maintainer-xkain-blue.svg?style=for-the-badge" alt="Maintenance du projet"></a>
  <a href="https://github.com/xkain/ESPSomfy-RTS-enhanced/stargazers"><img src="https://img.shields.io/github/stars/xkain/ESPSomfy-RTS-enhanced?style=for-the-badge&logo=github&color=blue" alt="Étoiles GitHub"></a>
</p>

<p align="center">
  <a href="https://my.home-assistant.io/redirect/hacs_repository/?owner=xkain&repository=ESPSomfy-RTS-enhanced&category=integration"><img src="https://my.home-assistant.io/badges/hacs_repository.svg" alt="Ouvrir ce dépôt dans le Marketplace de votre Home Assistant"></a>
</p>
<!-- ha-marketplace:exclude-end -->

<p align="center">
  <a href="https://xkain.github.io/ESPSomfy-RTS/guide/home-assistant/"><b>Documentation 🇫🇷</b></a> ·
  <a href="https://github.com/xkain/ESPSomfy-RTS"><b>Firmware ESPSomfy-RTS</b></a> ·
  <a href="README.md"><b>🇬🇧 English version</b></a>
</p>

**Vos équipements Somfy RTS dans Home Assistant, à jour même quand on appuie sur une télécommande.** ESPSomfy-RTS Enhanced relie Home Assistant à un appareil [ESPSomfy-RTS](https://github.com/xkain/ESPSomfy-RTS) : vos équipements, vos groupes, vos scènes et vos plannings y apparaissent tout seuls, avec leur position. **Tout reste chez vous** : les commandes partent vers l'appareil sur votre réseau local, et l'appareil renvoie aussitôt chaque changement d'état, sans compte, sans cloud ni interrogation périodique.

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="images/showcase-dark-fr.webp">
    <img src="images/showcase-light-fr.webp" alt="L'intégration dans Home Assistant sur ordinateur et sur téléphone : page de l'intégration, fiche de l'appareil et d'un équipement, panneau ESPSomfy RTS, scènes, plannings, sauvegardes" width="100%">
  </picture>
  <br>
  <sub>Huit vues de l'intégration, sur ordinateur et sur téléphone. <a href="https://xkain.github.io/ESPSomfy-RTS/guide/home-assistant/">Tout le détail dans la documentation →</a></sub>
</p>

> [!IMPORTANT]
> **Ce qu'il vous faut**
>
> - Un **appareil ESPSomfy-RTS** en service sur votre réseau, dont les équipements sont déjà appairés à leurs moteurs. Pour le fabriquer et l'installer, voir le [firmware ESPSomfy-RTS](https://github.com/xkain/ESPSomfy-RTS).
> - **Home Assistant 2026.8** ou plus récent. L'installation depuis le Marketplace intégré demande la **2026.11** ; avant, passez par HACS.

## Fonctionnalités

- **Tous vos équipements, sans rien saisir** : chaque équipement et chaque groupe devient une entité `cover`, avec sa position, l'inclinaison de ses lames et sa position favorite (My).
- **Toute la maison d'un geste** : une entité commande d'un seul ordre les stores, rideaux et volets roulants de l'appareil.
- **Un état toujours juste** : un mouvement lancé depuis une télécommande physique, un planning ou l'interface de l'appareil se voit aussitôt dans Home Assistant.
- **Les scènes de l'appareil** : chacune devient une scène Home Assistant, que l'appareil déroule lui-même.
- **Les plannings, pilotés d'ici** : activez, créez ou supprimez les plannings de l'appareil, y compris ceux qui lancent une scène ; leur prochaine et leur dernière exécution sont des capteurs.
- **Une télécommande en trop devient un bouton** : déclarez-la en **déclencheur** sur l'appareil, et chaque appui devient un événement Home Assistant, prêt à lancer une automatisation.
- **Un panneau dédié** : sans ouvrir l'interface de l'appareil, renommez un équipement, changez-le de pièce, réglez ses temps de course et d'inclinaison, inversez ses commandes ou sa position ; renommez vos groupes ou changez-les de pièce, créez un groupe libre et choisissez ses équipements, planifiez et sauvegardez.
- **Des sauvegardes sans y penser** : à la demande ou les jours de votre choix, les cinq dernières gardées, et une copie fraîche glissée dans chaque sauvegarde de Home Assistant.
- **Le firmware à jour depuis Home Assistant** : l'appareil se met à jour comme n'importe quel appareil, notes de version comprises.
- **Trouvé tout seul** : l'appareil est découvert sur le réseau ; sur un autre réseau (VLAN), ajoutez-le par son adresse IP.
- **Protégé ? Pas de souci** : l'intégration se connecte avec le PIN ou le mot de passe de l'appareil, et vous le redemande s'il change.
- **Venu de l'intégration d'origine ?** Une reprise guidée garde vos entités, leurs noms et leur historique.
- **Dans votre langue** : l'intégration et son panneau parlent les quatorze langues du firmware : allemand, anglais, danois, espagnol, français, hongrois, italien, néerlandais, polonais, portugais, suédois, tchèque, turc et ukrainien.

## Fonctionnalités détaillées

> [!TIP]
> <details>
> <summary><b>Dérouler le détail technique</b></summary>
>
> #### Ce que l'intégration crée
>
> | Appareil Home Assistant | Ce qu'il porte |
> | --- | --- |
> | **L'appareil ESPSomfy-RTS** | entité **Toute la maison**, scènes, boutons `Redémarrer`, `Sauvegarder` et `Télécharger la sauvegarde`, mise à jour du firmware, capteurs de diagnostic, dernière sauvegarde |
> | **Un équipement** | son entité `cover` (ou son interrupteur de contact sec), ses capteurs **Ensoleillement** et **Vent**, l'interrupteur **Capteur solaire**, la force du signal de ses télécommandes liées, ses plannings |
> | **Un groupe** | son entité `cover`, ses capteurs soleil et vent, ses plannings |
> | **Un déclencheur** (télécommande déclarée sur l'appareil) | une entité `event`, avec la touche appuyée et la force du signal reçu |
>
> Les zones suivent les pièces : à sa création, un équipement reçoit la zone qui porte le nom de sa pièce, et une zone changée dans Home Assistant le range dans la pièce du même nom sur l'appareil. Un renommage fait sur l'appareil est suivi ; un ajout ou une suppression recharge l'intégration d'elle-même.
>
> #### Actions
>
> Toutes s'appellent `espsomfy_rts_enhanced.<action>`.
>
> | Domaine | Actions |
> | --- | --- |
> | **Mouvement** | `open_shade`, `close_shade`, `stop_shade`, `set_shade_position`, `tilt_open`, `tilt_close`, `set_tilt_position` |
> | **Position calculée** | `set_current_position`, `set_current_tilt_position` : recaler l'affichage après une manœuvre non captée, sans rien émettre |
> | **Radio** | `send_command`, `send_step_command`, `set_my_position` |
> | **Capteurs Somfy** | `set_sunny`, `set_windy` |
> | **Plannings** | `create_schedule`, `create_scene_schedule`, `delete_schedule` |
> | **Appareil** | `reboot`, `backup`, `delete_backups` |
>
> #### Le panneau ESPSomfy RTS
>
> Six onglets : **Équipements**, **Groupes**, **Scènes**, **Plannings**, **Sauvegardes** et **Appareil**. Il s'ouvre par le bouton en haut de la page de l'intégration, à côté de **Ajouter un hub**, dans **Paramètres › Appareils et services** ; un interrupteur de l'onglet Appareil l'ajoute à la barre latérale. Réservé aux administrateurs. Ses cartes montrent l'état et les réglages ; un clic sur un nom ouvre la fenêtre de commande de Home Assistant.
>
> - **Équipements** : nom, pièce, temps de montée et de descente, temps d'inclinaison, inversion des commandes et inversion de la position.
> - **Groupes** : nom, pièce et type. Avec le micrologiciel v3, un groupe libre se crée ici et ses membres se cochent dans une liste ; le premier groupe d'un appareil se crée dans son interface. Les membres d'un groupe appairé se lient dans l'interface de l'appareil, qui les appaire au groupe.
>
> #### Sauvegardes et mises à jour
>
> - Une sauvegarde est un fichier rangé dans la configuration de Home Assistant ; les cinq plus récentes sont gardées.
> - Avant chaque sauvegarde de Home Assistant, chaque appareil sauvegarde sa configuration. Un appareil occupé, hors ligne ou en mouvement est passé, et la sauvegarde de Home Assistant se termine quand même.
> - La mise à jour du firmware passe par l'entité `update` de l'appareil. Un **canal développeur**, dans les options, propose aussi la dernière version de développement.
>
> #### Diagnostics et avertissements
>
> - Capteurs de l'appareil : réseau, Wi-Fi ou Ethernet, mémoire, heure du dernier redémarrage et, avec le firmware v3, sa cause. Elle est traduite : coupure de courant, plantage, redémarrage de sécurité, ou redémarrage préventif de l'appareil.
> - Les diagnostics se téléchargent depuis la page de l'appareil, à joindre à un signalement.
> - Des **avertissements** s'affichent dans les corrections de Home Assistant quand il vous reste quelque chose à faire : terminer la reprise de l'intégration d'origine, ou mettre à jour à la main un firmware que Home Assistant ne peut pas mettre à jour.
>
> #### Fonctionnement
>
> Les commandes partent vers l'appareil en HTTP ; l'état revient par une connexion WebSocket que l'appareil garde ouverte. Seules les mises à jour du firmware et leurs notes de version demandent un accès à Internet.
>
> </details>

## Ce que vous pouvez en faire

L'appareil sait déjà ouvrir et fermer à heure fixe ou au soleil. Home Assistant apporte ce qu'il ne voit pas seul :

- **Garder la fraîcheur** : au-delà de 26 °C dans le salon, et quand le soleil donne sur la façade sud, baisser les stores de cette façade à 30 %.
- **Protéger les stores bannes** : quand la station météo annonce des rafales, `set_windy` les fait remonter, comme un capteur de vent Somfy.
- **Dégager les issues** : quand un détecteur de fumée se déclenche, tout ouvrir avec l'entité **Toute la maison** (firmware v3).
- **Fermer en partant** : quand le dernier téléphone quitte la maison, fermer le rez-de-chaussée.
- **Ouvrir le portail en arrivant** : quand votre téléphone passe à moins de 100 m de la maison, ouvrir le portail. Il suffit que l'application Home Assistant du téléphone partage sa position.
- **Réveiller une télécommande oubliée** : un appui sur sa touche My allume les lumières du couloir.

Des recettes complètes et commentées sont dans [Recettes d'automatisation](https://xkain.github.io/ESPSomfy-RTS/guide/home-assistant/automations/).

## Firmware v2 ou v3

L'intégration fonctionne avec les deux lignées du firmware. Seules les fonctions ci-dessous changent de l'une à l'autre :

| Fonction | Firmware v2 | Firmware v3 |
| --- | --- | --- |
| Entité **Toute la maison** | non | oui |
| Position My déjà apprise par le moteur, recopiée sans rien émettre | non | oui |
| Temps d'inclinaison distincts à la montée et à la descente | non, un seul | oui |
| Plannings et scènes | non | oui |
| Force du signal des télécommandes liées | non | oui |
| Déclencheurs | non | oui |
| Cause du dernier redémarrage | non | oui |
| Redémarrage préventif, à heure fixe ou sur mémoire basse | non | oui |

## Installer en 3 étapes

1. **[Installer l'intégration](https://xkain.github.io/ESPSomfy-RTS/guide/home-assistant/installation/#install)** : dans le Marketplace (HACS avant la 2026.11), cherchez **ESPSomfy-RTS Enhanced**, téléchargez-la, puis redémarrez Home Assistant. Sur GitHub, le bouton bleu en haut de cette page vous y mène directement.
   *À la main : copiez `custom_components/espsomfy_rts_enhanced/` dans le dossier `config/custom_components/` de Home Assistant, puis redémarrez.*
2. **[Ajouter l'appareil](https://xkain.github.io/ESPSomfy-RTS/guide/home-assistant/installation/#add)** : il apparaît dans **Paramètres › Appareils et services**, prêt à être configuré. Sinon, ajoutez **ESPSomfy-RTS Enhanced** et donnez son adresse IP.
3. **[Saisir le PIN ou le mot de passe](https://xkain.github.io/ESPSomfy-RTS/guide/home-assistant/installation/#security)**, si l'appareil est protégé.

Vos équipements, groupes et scènes apparaissent aussitôt.

### Vous utilisez l'intégration d'origine ?

Si l'appareil est déjà dans Home Assistant par l'intégration d'origine de rstrouse (`espsomfy_rts`), installez ESPSomfy-RTS Enhanced et ajoutez l'appareil : elle propose de **reprendre** ses entités ou de l'ajouter à côté. La reprise vous fait désactiver l'ancienne entrée, puis montre un résumé à approuver. Vous pouvez revenir en arrière à chaque étape, et rien ne change avant votre approbation.

Vos entités gardent leur identifiant, leur nom affiché et leur historique ; l'appareil garde son nom et sa zone. Seules les entités de soleil et de vent peuvent changer de nom, si vous les aviez renommées, elles ou leur équipement. Un équipement repris garde son nom même si vous le renommez ensuite sur l'appareil : effacez son nom dans Home Assistant pour qu'il suive de nouveau l'appareil.

Le domaine change : un avertissement liste les automatisations et scripts qui appellent encore `espsomfy_rts.<action>`, et disparaît quand ces appels sont corrigés et l'ancienne entrée supprimée.

## Limites à connaître

- **Le RTS est une radio sans retour** : le moteur ne dit pas où il en est. La position est calculée d'après les temps de course ; une manœuvre que l'appareil n'a pas entendue la décale, et `set_current_position` la recale.
- **Une consigne égale à la position affichée n'émet rien** : si l'affichage s'est trompé, recalez-le d'abord.
- **Stop est la touche My** : sur un équipement à l'arrêt, il l'envoie à sa position favorite, comme une télécommande Somfy. Une porte de garage ou un portail à un bouton ne reçoit rien à l'arrêt.

Le détail est dans [Pièges et limites](https://xkain.github.io/ESPSomfy-RTS/guide/home-assistant/pitfalls-and-limits/).

## Besoin d'aide ?

- **La documentation** de l'intégration est dans l'onglet [Home Assistant](https://xkain.github.io/ESPSomfy-RTS/guide/home-assistant/) du site du projet, en français et en anglais.
- **Une question** : posez-la dans les [discussions](https://github.com/xkain/ESPSomfy-RTS/discussions).
- **Un bug** : [ouvrez une issue](https://github.com/xkain/ESPSomfy-RTS-enhanced/issues), avec la version de Home Assistant, celle du firmware, et les diagnostics de l'appareil (page de l'appareil › **Télécharger les diagnostics**).

## Licence et remerciements

Cette intégration prolonge [l'intégration d'origine](https://github.com/rstrouse/ESPSomfy-RTS-HA) de Robert Strouse (rstrouse), créateur d'ESPSomfy-RTS. Elle est publiée dans le domaine public : voir [LICENSE](LICENSE).
