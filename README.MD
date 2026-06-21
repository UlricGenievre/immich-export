# Immich Export Script

Ce projet fournit un script Python 3 robuste permettant d'exporter de manière incrémentielle et automatisée les photos et vidéos contenues dans Immich pour plusieurs utilisateurs. Ce script est optimisé pour s'exécuter directement sur un **NAS Synology** (comme le DS723+).

## 🚀 Fonctionnalités du script Python

Contrairement aux approches basées sur Docker ou des commandes Bash simplistes, ce script Python standard apporte :
*   **Compatibilité multi-versions d'Immich** : Détection dynamique et repli automatique entre les routes d'API (tente `GET /assets` puis bascule sur `POST /search/metadata`).
*   **Multi-utilisateurs** : Gère plusieurs clés API et utilisateurs dans une configuration unique.
*   **Organisation humaine (`YYYY/MM`)** : Trie vos médias par année et par mois de prise de vue (`fileCreatedAt` ou date de capture EXIF) dans le dossier de chaque utilisateur.
*   **Gestion intelligente des collisions** : Si deux fichiers portent le même nom le même mois, le script ajoute un suffixe court basé sur l'UUID de l'asset au lieu d'écraser la photo.
*   **Téléchargements incrémentiels rapides** : Utilise la taille du fichier sur le serveur pour sauter les médias déjà exportés.
*   **Téléchargements atomiques** : Écrit dans un fichier temporaire `.tmp` et le renomme uniquement lorsque le téléchargement est terminé avec succès. Cela empêche les coupures réseau de corrompre vos sauvegardes.
*   **Synchronisation propre (Pruning)** : Si un fichier est supprimé dans Immich, il est supprimé du dossier d'exportation (désactivable via configuration).
*   **Support SSL auto-signé** : Possibilité de désactiver la vérification SSL (très utile pour les accès réseau local en IP).
*   **Zéro dépendance externe** : Utilise uniquement la bibliothèque standard de Python 3, ne nécessitant aucune installation de paquet supplémentaire (comme `pip` ou `requests`).

---

## 🛠️ Configuration

1.  Copiez le fichier de configuration d'exemple :
    ```bash
    cp config.json.example config.json
    ```
2.  Éditez `config.json` avec vos propres paramètres :
    ```json
    {
      "immich_url": "http://192.168.1.50:2283/api",
      "export_dir": "/volume1/immich-export/data",
      "log_file": "/volume1/immich-export/export.log",
      "verify_ssl": true,
      "prune_deleted": true,
      "users": [
        {
          "username": "papa",
          "api_key": "VOTRE_CLE_API_1"
        },
        {
          "username": "maman",
          "api_key": "VOTRE_CLE_API_2"
        }
      ]
    }
    ```

---

## 💻 Exécution manuelle

Pour lancer manuellement l'exportation :
```bash
python3 immich-export.py
```
*(Optionnel) Vous pouvez également spécifier un chemin de configuration personnalisé :*
```bash
python3 immich-export.py /chemin/vers/votre/config.json
```

---

## 📅 Planification sur Synology DSM

Pour exécuter cet export automatiquement toutes les semaines sur votre NAS :

1.  Connectez-vous à **DSM** en tant qu'administrateur.
2.  Allez dans **Panneau de configuration** ➔ **Planificateur de tâches**.
3.  Cliquez sur **Créer** ➔ **Tâche programmée** ➔ **Script défini par l'utilisateur**.
4.  Configurez l'onglet **Général** :
    *   **Tâche** : `Export Immich`
    *   **Utilisateur** : `root` ou votre utilisateur avec les droits d'écriture sur le dossier d'export.
5.  Configurez l'onglet **Programmation** :
    *   **Exécuter les jours suivants** : Tous les dimanches (ou selon vos préférences).
    *   **Heure de début** : Dans la nuit (ex: `02:00`).
6.  Configurez l'onglet **Paramètres de tâche** :
    *   Saisissez la commande suivante (ajustez les chemins vers l'endroit où vous avez déposé le script) :
        ```bash
        /usr/bin/python3 /volume1/immich-export/immich-export.py /volume1/immich-export/config.json
        ```
7.  Cliquez sur **OK** pour enregistrer.

---

## ☁️ Sauvegarde distante (Backup)

Pour assurer la sécurité de vos photos au-delà du NAS, utilisez **Hyper Backup** de Synology pour sauvegarder le dossier `/volume1/immich-export/data` vers :
*   Un disque dur externe branché en USB.
*   Un autre NAS Synology distant.
*   Un stockage Cloud compatible (Synology C2, Backblaze B2, AWS S3, Wasabi...).

Hyper Backup gère automatiquement le versionning (pour restaurer à une date passée), la déduplication et le chiffrement de vos données.