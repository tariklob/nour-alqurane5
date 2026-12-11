# Qaïda Nourania — Version 3.5 (comptes + Al Madaniyya)

Plateforme à professeur unique et classe unique : comptes élèves, leçons de Qaïda, Coran et **Al Madaniyya** (12 chapitres vidéo + QCM), avec suivi de l'avancement de chaque élève par le professeur.

## Nouveautés 3.5
- **Al Madaniyya** intégré (menu « Al Madaniyya » côté élève) : 12 chapitres, vidéo de la playlist + QCM de 5 questions ; chapitre validé à partir de 80 %. Chapitres libres (ordre au choix).
- **Suivi professeur** : colonne « Al Madaniyya » dans la liste des élèves (chapitres validés, QCM passés, moyenne des meilleurs scores) et section détaillée par élève (statut, meilleur / dernier score, essais, 30 derniers QCM).
- Mêmes comptes pour tout : un seul identifiant par élève pour Qaïda, Coran et Al Madaniyya.
- **Persistance** : si `DATABASE_URL` (PostgreSQL) est défini, les données y sont stockées durablement (indispensable sur Render, dont le disque est éphémère). Sinon SQLite local (`qaida.db`).
- Nouvelles tables `madania_progress` et `madania_attempts` (créées automatiquement, sans toucher aux anciennes).

## Installation locale
```
python -m venv .venv
.venv\Scripts\Activate.ps1         (Linux/Mac : source .venv/bin/activate)
pip install -r requirements.txt
$env:SECRET_KEY="une-cle-aleatoire-longue"
$env:TEACHER_USERNAME="professeur"
$env:TEACHER_PASSWORD="un-mot-de-passe-long-et-unique"
python app.py
```
Puis http://127.0.0.1:5000

## Déploiement sur Render
1. Crée une base PostgreSQL Render et copie son *Internal Database URL* dans la variable `DATABASE_URL` du service web.
2. Définis aussi `SECRET_KEY`, `TEACHER_USERNAME`, `TEACHER_PASSWORD`, `COOKIE_SECURE=1`.
3. Commande de démarrage : `gunicorn app:app` (déjà dans `Procfile`).
Attention : une base PostgreSQL gratuite de Render expire après 30 jours ; pour un usage réel, prends un plan payant.

## Fichiers
- `app.py` : application Flask · `madania_data.py` : chapitres et QCM Al Madaniyya (à valider par l'enseignant) · `quran_data.py` : sourates · `templates/` : pages.

## Limites
- Les QCM Al Madaniyya sont des questions de démonstration à faire valider par un enseignant ; la lecture orale n'est pas évaluée.
- La vidéo affichée par chapitre dépend de l'ordre de la playlist YouTube (12 vidéos supposées dans l'ordre des chapitres) : à vérifier.
- Le texte et l'audio du Coran viennent de services tiers (voir l'ancien README : api.alquran.cloud, everyayah.com).
- Avant usage avec des mineurs : politique de confidentialité, autorisations des familles, sauvegardes.

## v4.4 : jeu des prépositions (حروف الجر) avec phrases et voix du professeur

- Nouveau jeu `games/horouf_al_jarr.html`, accessible dans **Cours d'arabe → Jeux** et depuis le cours « Le petit mot : les prépositions ».
- Le **professeur** ajoute ses phrases (« Phrases de la classe ») et enregistre sa voix (« Ma voix ») directement dans le jeu : tout est enregistré **dans la base de données** (tables `jarr_phrases` et `jarr_audio`) et **tous les élèves l'entendent**, sur n'importe quel appareil, sans export ni import.
- Les élèves ne peuvent que jouer (lecture seule, vérifié côté serveur : 403 pour toute écriture).
- Micro : l'enregistrement demande l'autorisation du navigateur (HTTPS requis : c'est le cas sur Render).
- Les enregistrements sont stockés en base (≈ 20-60 Ko chacun, 600 Ko maximum). Avec la base PostgreSQL gratuite de Render, pense à la durée de vie de 30 jours.
- Aucune migration à faire : les tables sont créées automatiquement au démarrage ; les comptes élèves ne changent pas.

## v4.5 : conjugaison + Harfy dans « Jeux d'apprentissage »

- **🔄 La conjugaison** (`games/conjugaison.html`) : tableaux de conjugaison (12 verbes réguliers, passé / présent / impératif, avec les parties qui changent en couleur) et 9 niveaux de jeu (conjuguer, reconnaître le temps, trouver le pronom, chrono). Lien aussi à la fin du cours « Le verbe ».
  - Le professeur ajoute ses **propres verbes réguliers** (racine de 3 lettres + voyelle du présent) : le jeu fabrique les 3 temps ; les élèves les retrouvent (niveau « Verbes du professeur »). Table `conj_verbs`.
  - Le professeur enregistre sa voix **sur chaque forme** pendant qu'il joue (bouton 🎤 sous la réponse).
- **🫧 Harfy** (`games/harfy.html`) : lettres, voyelles, tanwin, madd, mots. Le professeur gère les « Mots de la classe » (table `harfy_words`) et « Ma voix » (28 lettres, mots du jeu, mots de la classe).
- Les enregistrements de voix de tous les jeux sont dans la même table `jarr_audio` : un même mot enregistré une fois est entendu dans tous les jeux.
- Élèves : lecture seule (le serveur refuse toute écriture : 403). Aucune migration : les tables se créent au démarrage.

## v4.6 : ma voix pour « Lire et écrire » et « La créature des lettres »

- Nouvelle page **Espace professeur → 🎤 Enregistrer ma voix** (`/professeur/voix`) : les mots de toutes les leçons « Lire et écrire », ceux de la créature et d'autres mots libres, avec 🎤 / ▶ / suppression.
- Dans **Lire et écrire**, le professeur voit un bouton 🎤 sous chaque mot (leçons et dictée) ; dans **La créature des lettres**, un bouton 🎤 enregistre le mot en cours.
- Les élèves entendent la voix enregistrée (sinon la voix de synthèse, comme avant). Les enregistrements sont partagés avec tous les jeux (table `jarr_audio`).
- Fichiers : `games/voix.js` (nouveau), `templates/voix_prof.html` (nouveau), `app.py`, `templates/lire_ecrire.html`, `templates/teacher.html`, `games/creature_arabe.html`.


## v4.7 — La créature des lettres : 3 niveaux, mots de la classe, export de la voix
- Niveaux Facile / Moyen / Avancé (le niveau Avancé utilise les **mots de la classe**, saisis par le professeur avec leur traduction : `mot = traduction`), étoiles, pause, traduction affichée.
- Table `creature_words` (créée automatiquement) et API `/api/creature/words`, `/api/creature/words/save` (professeur uniquement pour l'écriture).
- Voix du professeur toujours dans `jarr_audio` ; dans « Ma voix », le bouton « 💾 Exporter ma voix » télécharge `voix_creature.js` (pour la version HTML autonome).
- Fichiers modifiés : `app.py`, `VERSION`, `README.md`, `games/creature_arabe.html`, `games/voix.js`.
