# Projektregler

## Kodstandarder

- Python: Följ PEP 8, använd type hints, docstrings på alla publika funktioner.
- JavaScript/TypeScript: ESLint + Prettier standarder.
- Shell-skript: Använd set -euo pipefail, citera alla variabler.
- All kod måste ha felhantering — låt aldrig exceptions propagera tyst.

## Git-konventioner

- Commit-meddelanden: `type(scope): beskrivning`
- Typer: feat, fix, refactor, test, docs, chore, ci
- Branch-namn: `type/kort-beskrivning`
- Committa alltid fungerande kod. Committa aldrig trasig state.

## Filorganisering

- En modul per fil, ett ansvar per modul.
- Tester speglar src-struktur: `src/foo/bar.py` → `tests/foo/test_bar.py`
- Konfigurationsfiler i projektrot eller .gemini/.
- Temporära filer i .tmp/ (alltid raderbara).

## Dokumentation

- Varje ny modul får en docstring som förklarar syfte.
- Komplex logik får inline-kommentarer som förklarar VARFÖR, inte VAD.
- Arkitekturbeslut dokumenteras i memory/decisions/.
