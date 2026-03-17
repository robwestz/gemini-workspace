---
name: project-bootstrap
description: Use this skill to create a new project from scratch within the workspace. Sets up directory structure, configuration, dependencies, and initial code.
---

# Projekt-bootstrap Skill

## Arbetsflöde

### 1. Samla krav
- Vilken typ av projekt? (Python-bibliotek, webapp, API, CLI-verktyg, datapipeline)
- Vilka ramverk? (Kolla context/stack.md för standardval)
- Vilket deployment-mål? (lokalt, Docker, moln)

### 2. Skapa struktur

**Python-bibliotek:**
```
projekt-namn/
├── pyproject.toml
├── src/projekt_namn/
│   ├── __init__.py
│   └── main.py
├── tests/
│   └── test_main.py
└── .gitignore
```

**FastAPI-app:**
```
projekt-namn/
├── pyproject.toml
├── app/
│   ├── __init__.py
│   ├── main.py
│   ├── routes/
│   ├── models/
│   └── services/
├── tests/
├── Dockerfile
└── .gitignore
```

### 3. Konfigurera
- Skapa pyproject.toml med lämpliga beroenden
- Konfigurera linting (ruff) och formatering
- Skapa initiala tester
- Konfigurera Docker vid behov

### 4. Verifiera
- Installera beroenden
- Kör initiala tester
- Verifiera att projektet bygger/startar

### 5. Dokumentera
- Logga skapandet i memory/log.md
