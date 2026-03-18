"""Application logger — single instance shared across the whole app.

For this take-home we use stdlib logging with a basic formatter.

In production this could be replaced with structlog for structured JSON output,
compatible with OTEL log collection and Grafana Loki or Datadog Log Management
"""

import logging

_handler = logging.StreamHandler()
_handler.setFormatter(logging.Formatter("%(asctime)s [%(levelname)s] %(name)s: %(message)s"))

logger = logging.getLogger("kensai")
logger.addHandler(_handler)
logger.setLevel(logging.INFO)
