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

### Policy Engine

- Define controles de seguridad tipo CIS.
- Permite versionado de políticas.
- Soporta validación de políticas con esquemas JSON.

### Remediation Engine

- Ejecuta playbooks de Ansible.
- Aplica correcciones idempotentes.
- Apoya roles reutilizables para cada control.

### Drift Detection (futuro)

- Monitoreo de cambios en configuraciones.
- Detección de desviaciones respecto al estado deseado.

### Reporting

- Produce resultados en JSON.
- Base para métricas de cumplimiento y dashboards.

---

## Estructura del proyecto

```text
scm_security/
├── core/
│   ├── scanner.py
│   ├── engine.py
│   └── checks.py
├── config/
│   └── cis_v1.json
├── playbooks/
│   └── remediate.yml
├── controller/
│   ├── api.py
│   └── db.py
├── deploy/
│   └── controller.service
├── scripts/
│   └── scan.sh
├── requirements.txt
└── README.md
```

---

## Requisitos

- Python 3.10+
- Ansible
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
python -m core.scanner --policy config/cis_v1.json --output results.json
```

Salida esperada:

```json
{
  "ssh_root_login": {
    "status": "FAIL",
    "expected": "no",
    "current": "yes"
  }
}
```

---

## Remediación

Ejecutar playbook de Ansible:

```bash
ansible-playbook playbooks/remediate.yml
```

Objetivo:

- Corregir configuraciones inseguras.
- Mantener idempotencia (no aplicar cambios innecesarios).

---

## Formato de políticas

Ejemplo (`config/cis_v1.json`):

```json
{
  "ssh_root_login": {
    "description": "Disable SSH root login",
    "expected": "no",
    "check": "grep PermitRootLogin /etc/ssh/sshd_config",
    "remediation": "ansible_role:ssh"
  }
}
```

---

## Testing

Se implementarán:

- Tests unitarios de checks individuales.
- Tests de integración del scanner y la remediación.
- Validación de políticas con JSON Schema.

---

## Roadmap

### Fase 1 (Actual)

- [x] Scanner básico funcional
- [x] Políticas en JSON
- [ ] Integración básica con Ansible

### Fase 2

- [ ] Validación de políticas con `jsonschema`
- [ ] Modularización de checks
- [ ] Logging estructurado

### Fase 3

- [ ] Implementación de roles Ansible por control
- [ ] Motor de remediación automático

### Fase 4

- [ ] Detección de configuration drift
- [ ] Ejecución periódica (cron/daemon)

### Fase 5

- [ ] Métricas de cumplimiento (CIS score)
- [ ] Dashboard o reporte avanzado

---

## Guía para colaboradores

### Convenciones

- Código en Python limpio y modular.
- Cada control de seguridad debe ser un check independiente.
- Las remediaciones deben ser idempotentes.
- No hardcodear valores: usar políticas.

### Flujo de trabajo

1. Crear nuevo check en `core/checks.py` o en `core/`.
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
