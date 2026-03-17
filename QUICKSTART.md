# Snabbstart — Autonomt Gemini Workspace

## Förutsättningar

- Node.js ≥ 18
- Python ≥ 3.10
- Git
- Gemini CLI (`npm install -g @google/gemini-cli`)
- uv (`powershell -c "irm https://astral.sh/uv/install.ps1 | iex"`)

## 1. Konfigurera API-nyckel

Redigera `.env` och `adk-backend/.env`:
```
GOOGLE_API_KEY=din-gemini-api-nyckel
```

## 2. Starta ADK Backend (valfritt men rekommenderat)

```powershell
.\scripts\start-backend.ps1
```

Eller med bash:
```bash
bash scripts/start-backend.sh
```

Backend startar på http://127.0.0.1:8000

## 3. Starta Gemini CLI

```bash
cd C:\Users\robin\workspace\gemini-workspace
gemini
```

## 4. Verifiera

I Gemini-sessionen:
- `/memory show` — Visar all laddad context
- `/skills list` — Visar tillgängliga skills
- `/agents list` — Visar konfigurerade agenter
- `/tools` — Visar tillgängliga verktyg

## 5. Prova features

### Delegera till subagent
```
@researcher Vad är de senaste uppdateringarna i Gemini CLI?
```

### Aktivera en skill
```
Skapa ett nytt Python-projekt med project-bootstrap skillen
```

### Headless mode (från terminal)
```bash
gemini -p "Analysera koden i adk-backend/agents/root_agent.py"
```

### Sessionsbriefing
```bash
bash scripts/session-briefing.sh
```

### Health check
```bash
bash scripts/health-check.sh
```

## Workspace-struktur

| Mapp | Innehåll |
|------|----------|
| `.gemini/` | CLI-konfiguration, policyer, agenter, skills |
| `adk-backend/` | ADK Python-backend med agents, tools, plugins |
| `context/` | Context-filer som importeras i GEMINI.md |
| `memory/` | Sessionslogg, lärdomar, beslut, mätvärden |
| `scripts/` | Automationsskript och headless-operationer |
| `docker/` | Dockerfile och docker-compose för deployment |
| `data/` | Lokala databaser (SQLite) |

## Operationslägen

1. **Interaktivt** — `gemini` (standard)
2. **Plan Mode** — `/plan` i session (researchar innan implementation)
3. **Headless** — `gemini -p "uppgift"` (för skript/CI)
4. **Autonomt** — Konfigurerat med `auto_edit` approval mode + policies

## Molnmigrering

Se `docker/` för containerisering. Deploybar till:
- DigitalOcean ($200 kredit)
- Azure ($100 kredit)
- Heroku ($13/mån × 24)
