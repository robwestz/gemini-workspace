---
name: incident-response
description: Use this skill when something breaks — a deployment fails, tests are failing, or an error is reported. Provides a structured incident response workflow.
---

# Incident Response Skill

## Arbetsflöde

### 1. Triage
- Läs hela felmeddelandet/rapporten
- Klassificera allvarlighet: P0 (system nere), P1 (stor feature trasig), P2 (mindre problem), P3 (kosmetiskt)
- Logga incidenten i memory/log.md

### 2. Undersök
- Använd @codebase_investigator för att spåra felet
- Kolla memory/metrics/failures.jsonl för relaterade tidigare fel
- Kolla memory/lessons.md för kända mönster
- Identifiera grundorsak vs symptom

### 3. Fixa
- För P0/P1: Tillämpa minimal fix för att återställa service, sedan ordentlig fix
- För P2/P3: Tillämpa ordentlig fix direkt
- Skapa alltid ett test som fångar detta fel

### 4. Verifiera
- Kör hela testsviten
- Om deployment-relaterat: verifiera fix i staging

### 5. Lär
- Uppdatera memory/lessons.md med grundorsak och fix
- Om detta är ett nytt mönster, lägg till i context/guardrails.md
- Registrera mätvärde: time-to-resolution
