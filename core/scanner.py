"""CLI ligero para ejecutar el motor de auditoría localmente.

Uso pensado para integrarse en pipelines y como entrypoint para `scripts/scan.sh`.
"""
import argparse
import json
import logging
import sys
from pathlib import Path

from .engine import ScannerEngine


def setup_logging():
	logger = logging.getLogger('scm_scanner')
	handler = logging.StreamHandler(sys.stdout)
	fmt = '%(asctime)s %(levelname)s %(name)s %(message)s'
	handler.setFormatter(logging.Formatter(fmt))
	logger.addHandler(handler)
	logger.setLevel(logging.INFO)
	return logger


def main():
	parser = argparse.ArgumentParser(description='SCM Security scanner')
	parser.add_argument('--policy', '-p', required=True, help='Ruta al JSON de políticas')
	parser.add_argument('--output', '-o', help='Archivo JSON para volcar resultados')
	args = parser.parse_args()

	logger = setup_logging()
	engine = ScannerEngine(policy_path=args.policy, logger=logger)
	results = engine.run()

	out = json.dumps({'results': results}, indent=2, ensure_ascii=False)
	if args.output:
		Path(args.output).write_text(out, encoding='utf-8')
		logger.info('Results written to %s', args.output)
	else:
		print(out)


if __name__ == '__main__':
	main()

