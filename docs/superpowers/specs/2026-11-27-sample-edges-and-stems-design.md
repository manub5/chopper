# Ajustement des samples à la souris et envoi au séparateur de stems

Deux étapes indépendantes, dans l’ordre ci-dessous. Chaque étape est testée et
fait l’objet d’un commit local en français, puis s’arrête pour validation.
Les fichiers audio sources restent en lecture seule.

## 1. Ajuster les bornes depuis le rectangle

Le survol du bord gauche ou droit d’un rectangle affiche le curseur de
redimensionnement horizontal. Au bouton gauche, glisser ce bord modifie
uniquement le début ou la fin du sample. Le rectangle, la durée et les valeurs
**Start offset (ms)** et **End offset (ms)** du tableau se mettent à jour
pendant le geste.

**Approche retenue :** passer par le même état et la même validation que le
tableau. La souris modifie le décalage en millisecondes entières par rapport
à la borne d’origine, en partant du décalage déjà appliqué. Conserver une
géométrie provisoire indépendante jusqu’au relâchement retarderait la mise à
jour et créerait deux représentations concurrentes.

- Un déplacement hors piste ou au-delà de l’autre borne s’arrête à la limite
  valide permise par la validation existante : pas d’extrait vide. Le retour
  de la souris dans la zone valide reprend l’ajustement normalement.
- Au relâchement d’un ajustement effectif, le sample devient actif sans
  modifier les marques. La préécoute automatique, si activée, joue une seule
  fois l’extrait ajusté, au relâchement. Un simple clic sans déplacement
  garde son comportement habituel.
- **Échap** rétablit le décalage de départ sans lancer de préécoute. Si le
  sample disparaît pendant le geste, celui-ci prend fin sans appliquer
  l’édition à un autre sample.
- Le BPM, la vitesse, la hauteur, le déplacement horizontal au bouton du
  milieu et le zoom à la molette restent inchangés. Aucun calage sur la mesure
  ou un zéro du signal. Si ce besoin se présente, consigner la question dans
  `docs/DECISIONS.md` avant de proposer un changement.
- Mettre à jour le README. Tester les deux bords, les valeurs déjà modifiées
  depuis le tableau, les limites, l’annulation, la préécoute activée et
  désactivée, et les gestes de navigation existants.

### Retouche de précision : Maj + glisser

Si **Maj** est maintenue au début du glisser d’un bord, chaque tranche de
4 pixels logiques déplace la borne de 5 ms, à gauche comme à droite,
indépendamment du zoom. Le mode choisi au début reste actif jusqu’au
relâchement. Le premier cran part de la valeur courante, même si celle-ci
n’est pas un multiple de 5 ms. Une limite de piste ou de durée peut arrêter
le dernier cran à moins de 5 ms.

Le glisser normal garde sa correspondance avec l’axe du temps : imposer un
cran de 5 ms à ce geste seul ne le rendrait pas plus précis quand un pixel
représente déjà davantage. Le mode précis réutilise le tableau, les limites,
Échap et la préécoute au relâchement, sans charger ni rendre d’audio pendant
le geste. Vérifier le même cran à deux zooms différents et documenter le
raccourci dans le README. Cette retouche reste dans l’étape 1.

## 2. Envoyer un sample au séparateur de stems

Ajouter **Send to stem separator** aux menus contextuels du tableau et des
rectangles, à côté de **Export**. L’action vise le sample sous le clic
sans changer la sélection ni les marques. Elle suit le choix de dossier
d’échantillons existant si aucun n’est configuré ; annuler ce choix n’écrit
aucun fichier et ne lance aucun processus.

**Approche retenue :** réutiliser le moteur d’export, comme pour les WAV de
glisser-déposer, dans un sous-dossier distinct. Un fichier temporaire pourrait
disparaître avant sa lecture par le séparateur ; réutiliser `dragged/`
mélangerait deux usages.

- Rendre la version courante du sample, retouches et vitesse comprises, en
  WAV 24 bits dans `<dossier d’échantillons>/stems/`. Le rendu correspond à la
  préécoute à la quantification près. Préserver les fichiers déjà présents
  en attribuant un nom distinct à chaque export.
- Une fois le WAV écrit, chercher `separateur-de-stems-ui` dans le `PATH` et
  le lancer en processus détaché, sans shell, avec les arguments `--file` et
  le chemin absolu du fichier passé en une seule valeur.
- Signaler distinctement une commande absente, un WAV disparu avant le
  lancement et un lancement impossible. Un échec d’export empêche le
  lancement ; le WAV reste disponible s’il a été créé et existe encore.
  Aucune dépendance ni aucun code du séparateur n’est ajouté.
- Tester le menu, le WAV et les erreurs sans exiger le séparateur installé.
  Tester aussi que la poignée ⠿ transmet une URL de fichier local, avec un
  chemin absolu contenant des espaces, que le destinataire peut convertir en
  chemin et lire.
