# Silo: superpowers (Feature Plans + Specs)

**Propósito:** Planes y specs de features grandes. Antes de implementar una feature importante, primero se escribe un plan y un spec aquí. Después se commitea el código siguiendo el plan.

---

## Contenido del silo

| Archivo | Tipo | Descripción |
|---------|------|-------------|
| `plans/2026-08-15-bezier-choreography.md` | Plan | Plan de implementación de bezier choreography (BLOQUE 58.13) |
| `specs/2026-08-15-bezier-choreography-design.md` | Spec | Spec de diseño de la feature (qué hace, cómo se ve, contratos) |
| `prompts/2026-10-29-bloque-75-migration-spec-prompt.md` | Prompt | Prompt de 8 dimensiones que produce el spec de BLOQUE 75 (migración del pipeline de sprites, 2 fases con gate) |
| `specs/2026-10-29-agent-context-handoff-design.md` | Spec | Diseño del handoff de contexto entre agentes: el repo como único canal (un worktree y una rama por agente, commits → handoff → `.synapse`) |
| `specs/2026-10-30-bloque-75-migration-spec.md` | Spec | Spec de BLOQUE 75: migración del pipeline de sprites en 2 fases con gate — Fase 1 los 8 sets de enemigos al pipeline (manifest + anchors, 0 FAIL, PNG intocables), Fase 2 el frame de gameplay como `LayerStack` + `DrawContext` con verificación pixel a pixel |
| `plans/2026-11-03-bloque-75-phase1-enemy-pipeline.md` | Plan | Plan de implementación de la **Fase 1** de BLOQUE 75 (9 tareas TDD: el auditor sobrevive a sets sin features, anchors en LF, los 3 campos nuevos del manifest, margen por set + `distinct`, los 8 manifests, los anchors medidos, descubrimiento de sets, las guardas del arte y el gate) |
| `specs/2026-11-03-bloque-75-phase2-layers-design.md` | Spec | Diseño de la **Fase 2**: el motor de capas del frame (`src/render/`: `Layer`, `LayerStack`, `DrawContext`), los tres niveles de "capa", las 30 capas del gameplay, los dos checkpoints (2A stack / 2B pipeline), el arnés de golden frames y la escala 1.05 del enemigo |
| `plans/2026-11-08-bloque-75-followups.md` | Plan | **Plan de acción de los 22 follow-ups** de BLOQUE 75 (los 13 de la revisión final de la release + los 9 de la revisión `gstack-review`). Ordenados en 7 tandas con dependencias, criterio de aceptación y riesgo por ítem: higiene del repo, cerrar los gates, el bundle, seguridad, la lista canónica de los sets, código muerto (requiere decisión del owner) y las truth anchors del bloque STATUS. Incluye un backlog no priorizado y la definición de terminado. **Ejecutado (parcial):** las tandas 2, 3 y 7 + 1.13 y 4.6 están en `docs/handoffs/HANDOFF-BLOQUE-75-FOLLOWUPS-PUERTAS-2026-11-11.md` |
| `specs/2026-11-10-bloque-76-contenido-de-primera-clase-design.md` | Spec | **BLOQUE 76 — el siguiente BLOQUE, para revisar y ejecutar.** La lista canónica de los sets de enemigos (hoy escrita a mano en 14 archivos: un set nuevo no lo dibuja, no lo audita y no lo exige el bundle) y las **6 fotos de referencia del frame con huella digital** (hoy se pueden regenerar en silencio, así que un cambio deliberado y uno accidental se ven igual). Incluye el diseño del módulo `src/anim/sets.py` (la expectativa y el descubrimiento, con la puerta que los une en el gate), la tabla de qué usa cada uno, los 2 checkpoints, el file map, los riesgos, las métricas de aceptación y **las dos contraposiciones que hay que probar a mano**. **Ejecutado:** el resultado está en `docs/handoffs/HANDOFF-BLOQUE-76-CONTENIDO-PRIMERA-CLASE-2026-11-10.md` |
| `plans/2026-12-09-fix-congelamiento-join-lowpass.md` | Plan | Fix del congelamiento en el primer "new game": `music.update()` llamaba `Channel.play(start=...)`, un argumento que pygame 2.6.1 no tiene, y el `TypeError` abortaba cada frame (update + draw + present) con el proceso vivo. El canal falso de la suite aceptaba `start`, asi que la garantia estaba verde sin existir. 5 tasks (la del `.exe` detras de un gate) + 3 contraposiciones. **Ejecutadas las 5 tasks (variante B, sin reinicio): la 3 pre-calienta la copia en el titulo y la 5 reconstruyo el `.exe`, republicado en v1.11.0 el 12/12** |

> **Convención:** los archivos tienen prefijo de fecha `YYYY-MM-DD-<feature>.md` para que sea fácil navegar cronológicamente.

---

## Token Budget

| Archivo/Pattern | Clasificación | Razón |
|-----------------|---------------|-------|
| `CONTEXT.md` | L (LOAD) | Misión del silo |
| `prompts/**` | L (LOAD) | El prompt que produce el spec |
| `plans/*.md` | L (LOAD) | Plan de implementación — leer ANTES de codear |
| `specs/*.md` | L (LOAD) | Spec de diseño — leer ANTES de codear |

> Las tres marcas `L (LOAD)`, `S (SKIP)`, `R (REFERENCE)` aparecen literalmente.

---

## Bridges

| Bridge | Recurso | Truth Anchor |
|--------|---------|-------------|
| plan ↔ spec | Cada plan tiene un spec correspondiente | `ls plans/ specs/ \| xargs -I{} basename {} .md \| sort -u` |
| plan ↔ git | Cada plan tiene commit de implementación | `git log --grep='$(basename plan .md)' --oneline` |

---

## Cuándo entrar a este silo

- ANTES de implementar una feature grande (BLOQUE nuevo).
- "¿Cómo se planeó esta feature originalmente?"
- Para features que tocan múltiples sistemas.

## Cuándo NO entrar

- Bug fix pequeño → ir directo a `src/`.
- Cambio visual iterativo → `tools/` con captura.

---

## Lock Status

**Estado:** Sin lock
| `plans/2026-11-03-bloque-75-phase2-layers.md` | Plan | Plan de implementacion de la **Fase 2** de BLOQUE 75: el motor de capas del frame (`src/render/`: `Layer`, `LayerStack`, `DrawContext`), las 30 capas del gameplay en orden medido, los dos checkpoints (2A el stack, 2B los enemigos por el pipeline) y el arnes de golden frames |
