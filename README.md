# SCM Security — Gestor de configuración y auditoría

Resumen rápido:

- Arquitectura modular en Python (`core`) con checks extensibles.
- Integración con Ansible para remediación idempotente (playbooks en `playbooks/`).
- CLI: `python -m core.scanner --policy config/cis_v1.json`.

Instalación (Linux):

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

Ejecución de ejemplo:

```bash
python -m core.scanner --policy config/cis_v1.json --output results.json
```

Próximos pasos (sugeridos):

- Añadir roles de Ansible para cada control y parametrizar `playbooks/remediate.yml`.
- Añadir `jsonschema` para validar `config/*.json` y soportar múltiples versiones.
- Implementar tests unitarios y de integración en `tests/`.
