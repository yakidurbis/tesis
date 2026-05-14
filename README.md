# SCM Security

## Gestor de Configuración y Auditoría de Seguridad para GNU/Linux

SCM Security es una plataforma de auditoría y remediación que ayuda a mantener la conformidad segura de servidores GNU/Linux. El proyecto combina un motor de políticas en JSON con un framework de checks extensibles y soporte para remediación mediante Ansible.

---

## Descripción del proyecto

SCM Security permite:

- Auditar configuraciones del sistema usando políticas definidas.
- Detectar desviaciones de configuración (*configuration drift*).
- Aplicar correcciones automatizadas mediante Ansible.
- Mantener un estado seguro y repetible en el tiempo.

El diseño es modular, escalable y orientado a automatización, alineado con prácticas de DevSecOps y Policy-as-Code.

---

## Arquitectura del sistema

### Scanner (`core.scanner`)

- Ejecuta auditorías de seguridad.
- Evalúa políticas definidas en JSON.
- Genera resultados estructurados para análisis y reporting.
- Opcionalmente persiste resultados en base de datos SQLite.

### Policy Engine

- Define controles de seguridad tipo CIS.
- Permite versionado de políticas.
- Soporta validación de políticas con esquemas JSON.
- Tipos de control: `file_parameter`, `file_content`, `service_status`, `file_permission`, `kernel_parameter`.

### Remediation Engine

- Ejecuta playbooks de Ansible.
- Aplica correcciones idempotentes.
- Apoya roles reutilizables para cada control.

### Drift Detection

- Compara resultados de escaneos consecutivos.
- Detecta desviaciones respecto al estado anterior.
- Clasifica eventos por severidad (high/info/medium).
- Persiste eventos en base de datos SQLite.

### Reporting

- Produce resultados en JSON.
- API REST con FastAPI para consultar resultados y eventos de drift.
- Base para métricas de cumplimiento y dashboards.

---

## Estructura del proyecto

```text
scm_security/
├── core/
│   ├── __init__.py
│   ├── scanner.py          # CLI entrypoint
│   ├── engine.py           # Motor de auditoría + factory de checks
│   ├── checks.py           # Implementaciones de checks
│   ├── drift.py            # Detección de configuration drift
│   ├── metrics.py          # Métricas de cumplimiento CIS
│   ├── reporting.py        # Generación de dashboard HTML
│   └── ansible_runner.py   # Wrapper para ansible-playbook
├── config/
│   ├── cis_v1.json         # Política de hardening CIS
│   └── policy_schema.json  # Validación JSON Schema
├── controller/
│   ├── api.py              # API REST FastAPI
│   └── db.py               # Modelos SQLAlchemy
├── playbooks/
│   ├── remediate.yml       # Playbook principal
│   └── roles/
│       └── ssh_hardening/  # Role de ejemplo
├── tests/
│   ├── __init__.py
│   ├── conftest.py
│   ├── test_checks.py
│   ├── test_engine.py
│   ├── test_drift.py
│   ├── test_metrics.py
│   └── test_reporting.py
├── scripts/
│   └── scan.sh
├── deploy/
│   └── controller.service
├── requirements.txt
└── README.md
```

---

## Requisitos

- Python 3.10+
- Ansible (para remediación)
- Linux (Ubuntu recomendado para pruebas iniciales)

---

## Instalación

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

---

## Uso básico

Ejecutar auditoría:

```bash
python -m core.scanner --policy config/cis_v1.json
```

Salida esperada:

```json
{
  "run_id": null,
  "results": [
    {
      "id": "5.2.10",
      "type": "file_parameter",
      "description": "Deshabilitar acceso root por SSH",
      "status": "pass",
      "detail": { ... }
    }
  ]
}
```

Ejecutar auditoría con persistencia en DB:

```bash
python -m core.scanner --policy config/cis_v1.json --db --node server01
```

Ejecutar con detección de drift:

```bash
python -m core.scanner --policy config/cis_v1.json --db --node server01 --drift
```

Ejecución periódica (watch mode):

```bash
python -m core.scanner --policy config/cis_v1.json --db --node server01 --drift --watch --interval 3600
```

Generar reporte HTML:

```bash
python -m core.scanner --policy config/cis_v1.json --db --report report.html
```

---

## Ejecución periódica

### Watch mode (scanner)

```bash
python -m core.scanner --policy config/cis_v1.json --db --drift --watch --interval 3600
```

Ejecuta el scan en bucle cada `--interval` segundos. Cada ciclo persiste
resultados, detecta drift y (opcional) remedia.

### Systemd timer (Linux)

```bash
# Instalar service + timer
sudo cp deploy/scanner.service /etc/systemd/system/
sudo cp deploy/scanner.timer /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now scanner.timer

# Ver estado
sudo systemctl status scanner.timer
sudo journalctl -u scanner.service
```

El timer ejecuta el scanner cada hora con persistencia y drift detection.

---

## Remediación

### Automática (motor de remediación)

```bash
python -m core.scanner --policy config/cis_v1.json --remediate
```

El motor:
1. Filtra controles con status `fail` que tengan `remediation.role` definido.
2. Agrupa por rol para evitar ejecuciones duplicadas.
3. Ejecuta `ansible-playbook playbooks/remediate.yml -e "target_role=<rol>"`.

### Manual (Ansible)

```bash
ansible-playbook playbooks/remediate.yml
```

### Dry-run

```bash
python -m core.scanner --policy config/cis_v1.json --dry-run
```

Objetivo:
- Corregir configuraciones inseguras.
- Mantener idempotencia (no aplicar cambios innecesarios).

---

## Formato de políticas

Ejemplo (`config/cis_v1.json`):

```json
{
  "policy_name": "Hardening_Base_Linux",
  "version": "1.0",
  "controls": [
    {
      "id": "5.2.10",
      "type": "file_parameter",
      "description": "Deshabilitar acceso root por SSH",
      "file_path": "/etc/ssh/sshd_config",
      "parameter": "PermitRootLogin",
      "expected_value": "no"
    }
  ]
}
```

Tipos de control soportados:
- `file_parameter` — parámetro key/value en archivo plano
- `file_content` — búsqueda de patrón regex en archivo
- `service_status` — estado de servicio systemd
- `file_permission` — permisos, owner y grupo de archivo
- `kernel_parameter` — parámetros sysctl

---

## Testing

```bash
pytest tests/ -v
```

Tests implementados:
- Tests unitarios de cada tipo de check.
- Tests del motor de auditoría (engine + factory).
- Tests de detección de drift.
- Validación de políticas con JSON Schema (integrada).

---

## API REST

Iniciar el controller:

```bash
uvicorn controller.api:app --host 0.0.0.0 --port 8000
```

Endpoints:
- `GET /api/v1/drift` — eventos de drift
- `GET /api/v1/scans` — resultados de escaneos (filtro por `run_id`, `node`)
- `GET /api/v1/metrics?run_id=...` — métricas de cumplimiento (score, categorías, tendencia)
- `GET /api/v1/report?run_id=...` — dashboard HTML completo
- `GET /api/v1/status` — estado del nodo y últimos runs

---

## Roadmap

### Fase 1 (Actual)

- [x] Scanner básico funcional
- [x] Políticas en JSON
- [x] Integración básica con Ansible

### Fase 2

- [x] Validación de políticas con `jsonschema`
- [x] Modularización de checks (5 tipos)
- [x] Logging estructurado (JSON)

### Fase 3

- [x] Implementación de roles Ansible por control (ssh_hardening)
- [x] Motor de remediación automática

### Fase 4

- [x] Detección de configuration drift
- [x] Persistencia en base de datos (SQLite)
- [x] Ejecución periódica (systemd timer + watch mode)

### Fase 5

- [x] Métricas de cumplimiento (CIS score)
- [x] Dashboard o reporte avanzado (HTML)

---

## Guía para colaboradores

### Convenciones

- Código en Python limpio y modular.
- Cada control de seguridad debe ser un check independiente.
- Las remediaciones deben ser idempotentes.
- No hardcodear valores: usar políticas.

### Flujo de trabajo

1. Crear nuevo check en `core/checks.py`.
2. Añadir política en `config/`.
3. Crear rol de Ansible si aplica.
4. Añadir test correspondiente.

---

## Objetivo final

Construir un sistema capaz de:

- Automatizar el hardening de Linux.
- Detectar y corregir desviaciones de configuración.
- Mantener cumplimiento continuo con estándares de seguridad.
- Servir como base experimental para validación académica o tesis.

---

## Notas importantes

- Proyecto en desarrollo activo.
- No usar en producción sin validación previa.
- Diseñado inicialmente para entornos controlados.

---

## Licencia

(TODO)
