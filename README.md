# MediGuide — Consultation Simplifiée de Notices de Médicaments (RAG en Français)

Application web claire et accessible permettant de rechercher **64 médicaments courants** (utilisés en France et au Maroc), de consulter leurs notices rédigées dans un français simple, d'analyser ses propres documents PDF de santé et de poser des questions appuyées sur les textes des notices.

---

## Fonctionnalités principales

- **Répertoire de 64 médicaments courants en français** : *Doliprane, Efferalgan, Dafalgan, Advil, Nurofen, Voltarène, Spasfon, Augmentin, Clamoxyl, Zithromax, Mopral, Gaviscon, Smecta, Imodium, Ventoline, Aerius, Zyrtec, Solupred, Glucophage, Levothyrox, Tahor, Amlor, Kardégic, Plavix, Eliquis, Tardyféron, ZymaD*, etc., classés par grandes catégories simples (*Douleur et fièvre*, *Antibiotiques*, *Estomac et digestion*, *Allergies*, *Asthme et respiration*, *Cœur et tension*, *Diabète*, *Thyroïde et hormones*, *Anxiété et système nerveux*, *Vitamines et carences*).
- **Fiches de lecture claires** : *À quoi sert ce médicament*, *Posologie habituelle*, *Contre-indications*, *Précautions et interactions*, *Effets indésirables*, *Grossesse et allaitement*, avec photographies réelles pour les spécialités photographiées.
- **Questions sur les notices (recherche documentaire RAG)** : réponses formulées en français naturel à partir des extraits pertinents des notices indexées, avec affichage de l'extrait consulté.
- **Analyse de notices PDF** : import d'un fichier PDF personnel, synthèse automatique en français et questions ciblées avec indication du numéro de page.
- **Comparaison côte à côte** : comparaison simple de deux médicaments sur leurs usages, posologies, contre-indications et effets secondaires.

---

## Installation et lancement sous Windows (PowerShell)

### 1. Prérequis
- **Python 3.11+**
- **Node.js 18+** et `npm`
- *(Optionnel)* **Ollama** (`ollama pull llama3` puis `ollama serve`) pour utiliser un modèle local Llama 3

### 2. Configurer et lancer le serveur Python (`http://localhost:8000`)
```powershell
Copy-Item .env.example .env
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r backend\requirements.txt

Set-Location backend
..\.venv\Scripts\python.exe -m uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```

### 3. Installer et lancer l'interface web (`http://localhost:5173`)
Dans un second terminal PowerShell :
```powershell
Set-Location frontend
npm install
npm run dev -- --host 0.0.0.0 --port 5173
```
Ouvrir ensuite **`http://localhost:5173`** dans le navigateur.

---

## Vérification et tests automatisés

```powershell
# Tests unitaires et API backend
.\.venv\Scripts\python.exe -m pytest backend\tests -v

# Compilation de vérification frontend
Set-Location frontend
npm run build
```

---

## Avertissement médical

> Les informations présentées dans cette application sont fournies exclusivement à titre documentaire et pédagogique à partir de notices de médicaments. Elles ne remplacent jamais la consultation d'un médecin ou le conseil d'un pharmacien et ne constituent en aucun cas une prescription médicale.
