# NocSSH

Gestionnaire graphique de tunnels SSH pour Windows 10/11. L'application utilise `ssh.exe` (OpenSSH Windows) comme sous-processus : elle ne réimplémente pas SSH et ne stocke aucun mot de passe.

## Architecture

Python 3.11 + PySide6 fournit l'interface native; OpenSSH Windows gère les connexions; PyInstaller fabrique un exécutable autonome `--onefile`. La configuration JSON se trouve dans `%APPDATA%\\NocSSH\\config.json`.

## Installation et build

1. Installer Python 3.11+ et le composant Windows facultatif **OpenSSH Client**.
2. Exécuter `build.bat` depuis le dépôt.
3. Récupérer `dist\\NocSSH.exe`.

Pour le développement : `py -m venv .venv`, `.venv\\Scripts\\activate`, `pip install -r requirements.txt`, puis `python src\\main.py`.

Les clés privées restent à leur emplacement. Pour une clé avec passphrase, utiliser `ssh-agent`; NocSSH ne mémorise aucune passphrase.

## État du projet

Le prototype fournit une interface sombre, plusieurs tunnels (-L, -R, -D), édition et suppression, appels OpenSSH, import basique de `~/.ssh/config`, ouverture d'un terminal, tray, reconnexion exponentielle et démarrage auto par tunnel. Les réglages de démarrage Windows, kill switch, proxy système, groupes, graphes de latence, raccourcis globaux, gestion de clés et export de journal restent à implémenter. Le binaire doit être construit sur Windows avec `build.bat`.
