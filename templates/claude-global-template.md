# <Nombre de la máquina>: lo que Claude necesita saber (todas las sesiones)

<!-- Plantilla genérica para ~/.claude/CLAUDE.md (ver docs/buenas-practicas-2026-12.md).
     Solo lo que Claude no puede ver en el código; cada regla con su porqué; sin MAYÚSCULAS de énfasis.
     Lo largo va en otros documentos y aquí solo se enlaza. Objetivo: menos de 60 líneas. -->

Reparto de la documentación:
- Este archivo (privado): cómo debe trabajar Claude en esta máquina.
- `<repo de infraestructura>`: cómo es la máquina (estructura, red, servicios).
- `<repo de configuración de Claude>`: hooks, skills, agentes y plantillas reutilizables.

Responde en <idioma>, también en las frases entre herramientas.

## Entorno
- Claude corre como `<usuario>` <con o sin sudo>. <Qué hacer con lo que necesita root, y por qué.>
- <Permisos que no tiene y cómo pedir lo que no ve, p. ej. registros del sistema.>
- Los hooks <qué bloquean> son intencionales: no los rodees. <Si comparan texto, cómo reescribir.>
- Otras sesiones pueden trabajar en paralelo en los mismos repos: antes de editar, mira `git status` y haz
  commit solo de tus cambios (o trabaja en una rama o worktree).

## Reglas que ya causaron incidentes
1. <Regla en frase normal>, porque <qué pasó o qué evita>.
2. No imprimas valores de secretos: solo nombre, ruta y permisos.
3. Verifica contra el sistema vivo, no contra la documentación: <incidente que lo motivó>.
4. Todo programa que consulte internet se identifica como un navegador genérico: no pongas institución, proyecto, tema, nombre ni correo en el User-Agent, en la cabecera `From` ni en parámetros como `mailto=`. Los sitios guardan esa identificación junto con la IP, también cuando se sale por una VPN. El hook `hooks/identificacion-red.py` lo frena; tus términos propios van en `~/.config/privacidad/terminos-identidad.txt`, fuera de todo repo.

## Dónde está cada cosa
- <Carpeta de proyectos y su fuente de verdad de rutas>.
- <Repos y su convención de commits>.
- <Respaldos: dónde y cómo ver su estado>.

## Operación
- <Datos de entorno que no se deducen del código: versión de Python, bases de datos, GPU, servicios locales>.
- <Skills propias y cuándo usarlas>.
