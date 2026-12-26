"""Run pytest inside the Home Assistant image.

Home Assistant must load before pytest's plugins import httpx. The newest test
toolkit targets 2026.10.4 and imports a logger helper that later versions removed.
"""

import sys

import homeassistant  # noqa: F401
from homeassistant.components import logger

if not hasattr(logger, "_clear_logger_overwrites"):
    logger._clear_logger_overwrites = lambda hass: None

import pytest

sys.exit(pytest.main(sys.argv[1:]))
