# Buenas prácticas de Claude Code (diciembre de 2026)

Resumen aplicado de «Rethinking Claude Code best practices» (Lydia Hallie, blog de claude.dev, 16-dic-2026:
<https://claude.dev/blog/rethinking-claude-code-best-practices/>) y de lo que funcionó al aplicarlo en un
servidor personal. Las plantillas están en `templates/settings-ejemplo.json` y `templates/claude-global-template.md`.

La idea central: las buenas prácticas pasaron del prompt a la configuración. Lo que antes hacía la persona
(guiar, aprobar, decir que no, revisar y arrancar sesiones) ahora lo hacen el modelo, el modo automático, las
reglas de bloqueo y el entorno, las pruebas y hooks, y una sesión que coordina a otras.

| Antes lo hacía la persona | Ahora lo hace |
|---|---|
| Guiar | El modelo, con un CLAUDE.md corto |
| Aprobar | El modo automático |
| Decir que no | Reglas `deny`, hooks y el sandbox |
| Revisar | Pruebas, un hook al terminar, CI y un revisor «fresco» |
| Arrancar sesiones | Tú, o una sesión que coordina |

## 1. CLAUDE.md corto

- Solo lo que Claude no puede ver en el código: hechos no obvios, el comando exacto de las pruebas, decisiones
  vigentes y reglas que de verdad importan.
- Cada regla con su porqué: «usa X en Y, porque Z» también le dice dónde no hace falta.
- Sin MAYÚSCULAS de énfasis (IMPORTANTE, NUNCA, SIEMPRE): los modelos actuales las aplican de más. La regla se
  conserva como frase normal.
- Fuera: recorridos de carpetas, «piensa a fondo» (eso es el nivel de esfuerzo), procedimientos paso a paso
  (van a una skill o a `docs/`), arreglos de errores viejos, bitácoras y lo que un linter o un hook comprueba.
- Lo que se quita no se borra: se mueve a `docs/` y el CLAUDE.md lo enlaza.
- Herramientas: `/doctor prompt-audit` (revisa CLAUDE.md y skills contra el modelo actual) y `/context`
  (cuánto espacio ocupan). Repítelo al cambiar de modelo.
- Una regla que no se puede romper no se deja como texto: se convierte en regla `deny`, hook o chequeo de CI.

## 2. Modo automático

- Es el modo por defecto. Un clasificador revisa casi todo lo que no es leer o editar archivos del proyecto.
- Revisa tus reglas `allow` viejas con `/permissions`: las amplias se ignoran, pero las específicas (p. ej.
  `Bash(git push *)`) se saltan el clasificador, incluso para `git push --force`.
- Describe lo que confías en `autoMode` dentro de `~/.claude/settings.json`: `environment`, `allow`,
  `soft_deny` (bloquear salvo que lo pidas) y `hard_deny` (bloquear siempre).
- Incluye siempre `"$defaults"` en cada lista. Si falta, tu lista **reemplaza** las reglas de Anthropic.
- Después: `claude auto-mode config` (lo que queda en uso) y `claude auto-mode critique` (busca ambigüedades y
  contradicciones). Vale la pena dos rondas de crítica.
- Trampas que encontró la crítica:
  - Una regla de «no mandar datos a IA de terceros» puede bloquear al propio Claude: di que leer está
    permitido y que lo prohibido es enviarlos o armar un flujo que los envíe.
  - Un respaldo cifrado hacia la nube puede parecer exfiltración: permítelo explícitamente.
  - Las rutas deben ser idénticas en todas las reglas.
  - «Solo lectura» de un repo ajeno choca con «no clonar». Enumera las lecturas permitidas y cierra las
    variantes que equivalen a clonar: tarball, zipball, codeload, gestores de paquetes y submódulos.
- `autoMode` vive en tu configuración personal y no viaja a las sesiones en la nube.

## 3. Reglas `deny` para lo que no se puede deshacer

- Pregunta clave: si Claude se equivoca una vez, ¿se puede revertir? Si no, va como regla.
- Secretos: una regla `Read` por cada archivo ignorado por git que tenga secretos. `Read(./.env)` solo cubre la
  carpeta de arranque: usa `**/.env`, `**/.env.local`, `**/.env.*.local`, `**/.env.production`. Evita `.env*`
  si tus sesiones necesitan editar `.env.example`.
- Llaves de tu carpeta personal (`~/.ssh`, `~/.aws`, `~/.config/gh`) en tu configuración personal.
- Comandos irreversibles: reglas `Bash` (o un hook PreToolUse). Una regla `Bash` solo compara el texto:
  `git checkout -- .` no es lo mismo que `sh -c '...'`.
- Un hook PreToolUse que compara texto es determinista, pero también frena mensajes de commit o heredocs que solo
  mencionan la palabra. Reescribir el texto es la salida correcta; no lo rodees.

## 4. Sandbox

- `/sandbox` (Linux: `bubblewrap` y `socat`) limita qué leen, escriben y a qué hosts llegan los comandos y todo
  lo que arrancan, incluidas las dependencias.
- Configuración estricta: `enabled: true`, `failIfUnavailable: true`, `allowUnsandboxedCommands: false`,
  `autoAllowBashIfSandboxed: false`, y `credentials.envVars` con cada token de tu shell en modo `deny`.
- No es una frontera de seguridad absoluta. En un servidor que Claude administra conviene activarlo por
  proyecto de código, no global, porque bloquearía tareas legítimas de operación.
- Ojo: con `failIfUnavailable: true`, si falta una dependencia del sandbox, Claude Code no arranca.

## 5. Pruebas que Claude tiene que pasar

- Antes de cambiar código, pide las pruebas de aceptación y revísalas (es más corto que revisar todo el cambio).
  Las e2e, de propiedades y diferenciales son más difíciles de engañar que las unitarias.
- `scripts/check.sh` con todo lo que debe pasar antes de un PR, y una skill `verify` que corre la app como la
  usaría alguien.
- Un hook `Stop` que corre `check.sh`: código de salida 2 lo devuelve a trabajar, 0 lo deja terminar, cualquier
  otro se toma como hook roto. Limítalo a tres intentos. Protege con reglas `deny Edit` el hook, los settings,
  `check.sh` y las pruebas de aceptación.
- Los hooks corren fuera del sandbox: el artículo los limita a sesiones en la nube.

## 6. CI, revisión y orquestación

- La misma CI en cada PR, `CODEOWNERS` para lo que decide qué pasa, y protección de la rama principal.
- Un Claude distinto del que escribió el código revisa primero, con un `REVIEW.md` corto que limite los
  detalles menores a cinco, para no entrar en rondas infinitas de arreglos.
- Una sesión puede coordinar a otras. Si varias sesiones (Claude, Codex) trabajan en el mismo repo, cada una
  revisa `git status` antes de editar y hace commit solo de lo suyo, o trabaja en su rama o worktree.

## 7. Detalles útiles que el artículo no cubre

- `cleanupPeriodDays`: por defecto, Claude Code borra las conversaciones que llevan 30 días sin usarse. Si
  quieres poder retomarlas o buscarlas después, súbelo (p. ej. a 365).
- Skills y servidores MCP que solo usa un proyecto (p. ej. los de un proveedor de nube): instálalos en ese
  proyecto, no a nivel usuario. Sus descripciones ocupan contexto en todas las sesiones y, si su sesión caduca,
  fallan en cada arranque.
