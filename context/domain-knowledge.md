# Domänkunskap

## Gemini CLI Internals

- Config-hierarki: hardcoded < system-defaults < user < project < system < env < CLI args
- GEMINI.md stödjer @import med 5 nivåer av nesting
- save_memory verktyget persisterar fakta till ~/.gemini/GEMINI.md
- Headless mode: `gemini -p "prompt"` returnerar text till stdout
- JSON output: `gemini -p "prompt" --output-format json`
- Session resume: `gemini -r` eller `gemini --resume`
- Checkpoints lagras i ~/.gemini/history/<project_hash>

## ADK Python Internals

- Agenttyper: LlmAgent, SequentialAgent, ParallelAgent, LoopAgent
- Session services: InMemory, SQLite, Database, VertexAI
- Memory services: InMemory, VertexAI MemoryBank, VertexAI RAG
- Runner-klassen orkestrerar agent-exekvering med session/memory/artifact-services
- A2A-brygga: `from google.adk.a2a.utils.agent_to_a2a import to_a2a`
- `adk web` startar dev UI
- `adk api_server` startar FastAPI-server

## Student Pack-resurser

- DigitalOcean: $200 kredit, använd för produktions-VPS
- Azure: $100 kredit, använd för backup/failover
- Heroku: $13/mån × 24 = $312 totalt, prototyp-deployments
- MongoDB Atlas: $50 kredit, delat minne över instanser
- Datadog: 10 servrar Pro i 2 år, infrastruktur-monitoring
- New Relic: Gratis, $300/mån värde, APM
- Sentry: 50K events, felspårning
- Doppler: Secrets management
- 1Password: 1 år, credential-lagring
- LocalStack: AWS-emulering för lokal utveckling
