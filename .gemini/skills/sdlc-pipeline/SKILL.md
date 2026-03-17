---
name: sdlc-pipeline
description: Use this skill for full software development lifecycle tasks — from requirement analysis through coding, testing, code review, and deployment. Handles the complete cycle autonomously.
---

# SDLC Pipeline Skill

## Arbetsflöde

### 1. Kravanalys
- Tolka användarens begäran till specifika, testbara krav
- Kolla memory/decisions/ för relevanta tidigare beslut
- Om tvetydigt, använd ask_user för att klargöra

### 2. Planering (automatisk Plan Mode)
- Gå in i plan mode för uppgifter med fler än 3 filer
- Researcha befintlig kodbas med @codebase_investigator
- Designa implementationsansatsen
- Lista alla filer som ska skapas/modifieras
- Avsluta plan mode med godkänd plan

### 3. Implementation
- Delegera till @code-writer för varje fil
- Följ befintliga kodmönster
- Skapa filer en i taget, testa inkrementellt

### 4. Testning
- Delegera till @tester för att skapa enhetstester
- Kör hela testsviten: `python -m pytest`
- Om tester misslyckas, fixa och kör om
- Mål: 100% av ny kod har tester

### 5. Kodgranskning
- Delegera till @reviewer för kvalitetskontroll
- Åtgärda alla KRITISKA och VARNING-fynd
- FÖRSLAG är valfria men föredragna

### 6. Commit & Deploy
- Stagea ändringar: `git add <specifika filer>`
- Committa med konventionellt format: `type(scope): beskrivning`
- Om deployment begärs, delegera till @deployer

### 7. Dokumentation
- Uppdatera relevant dokumentation
- Logga aktiviteten i memory/log.md
- Registrera eventuella beslut i memory/decisions/
