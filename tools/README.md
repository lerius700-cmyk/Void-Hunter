# `tools/` — utilidades de desarrollo

Nada de este directorio entra en el `.exe`: `build.spec` sólo empaqueta `Assets/`.
Ningún módulo de `src/` importa nada de acá.

| Carpeta | Qué vive ahí |
|---|---|
| `capture/` | capturas de pantalla y frames de verificación |
| `sprites/` | generación y post-proceso de sprites (naves, asteroides, galaxias) |
| `release/` | scripts de las releases v1.1.0 → v1.4.0 |
| `debug/` | herramientas de debug ad-hoc |
| `checks/` | smoke tests y verificaciones ad-hoc (no forman parte de `pytest tests/`) |
| `migrations/` | one-shot de migración: BLOQUE 60, SF+SM y el verificador de BLOQUE 83 |
| `sprite_pipeline/` | pipeline de sprites (BLOQUE 74): audit, run, repair, verify_contract |
| `playtest_out/` | capturas de sesión, gitignored |

En la raíz quedan los cuatro que usan los tests o el build:
`regen_status.py`, `repo_budget.py`, `verify_clean_copy.py` y `setup_build_venv.bat`.

**Reglas**

- Los assets binarios no se editan a mano: se regeneran con los scripts de acá.
- Los scripts de `release/` tienen rutas absolutas a `D:\AI\void-hunter` y están
  rotos en esta máquina: sirven como registro de cómo se publicó cada release.
- `verify_bloque83_move.py` comprueba que la mudanza de BLOQUE 83 no cambió ninguna
  ruta resuelta. Se corre contra el commit anterior a la mudanza:
  `python tools/migrations/verify_bloque83_move.py --base 92fa650`.
