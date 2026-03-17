---
name: self-improve
description: Use this skill when the system needs to analyze its own performance, learn from failures, optimize processes, or update its own context and guardrails. Activated after repeated errors or when explicitly asked to improve.
---

# Självförbättringsskill

## Syfte

Analysera systemprestanda, identifiera mönster i fel, och uppdatera workspace-konfigurationen för att förhindra framtida problem.

## Arbetsflöde

### 1. Samla data

Läs följande filer för analys:
- `memory/metrics/failures.jsonl` — Senaste tool/agent-fel
- `memory/metrics/performance.jsonl` — Exekveringstidsdata
- `memory/metrics/metrics.jsonl` — Generella mätvärden
- `memory/lessons.md` — Aktuell lärdomsdatabas
- `context/guardrails.md` — Aktuella guardrails

### 2. Analysera mönster

Leta efter:
- Upprepade fel med samma grundorsak
- Prestandaförsämringstrender
- Saknade guardrails för vanliga felmönster
- Lärdomar som borde promoveras till guardrails

### 3. Agera

Baserat på analys:
- Lägg till nya poster i `context/guardrails.md` för återkommande felmönster
- Uppdatera `memory/lessons.md` med nya insikter
- Föreslå ändringar i agent-prompts om agenter konsekvent misslyckas
- Föreslå policy-uppdateringar om verktygsbehörigheter orsakar problem
- Uppdatera `context/domain-knowledge.md` med nyupptäckta fakta

### 4. Rapportera

Producera en strukturerad rapport:
- **Analyserad period**: datumintervall
- **Fel**: antal, topp feltyper, mest drabbade verktyg
- **Prestanda**: genomsnittliga trender för uppgiftslängd
- **Åtgärder vidtagna**: vad som uppdaterades
- **Rekommendationer**: vad som kräver mänsklig intervention

## Triggers

Denna skill bör aktiveras:
- Efter 5+ fel i en enda session
- Vid början av varje dag (via headless mode cron)
- När det explicit begärs av användaren
- Efter ett deployment-misslyckande
