# -*- coding: utf-8 -*-
"""Basit dosya + konsol günlükleme."""
import logging
import os
import sys

from app.constants import LOG_PATH


def get_logger(name: str) -> logging.Logger:
    logger = logging.getLogger(name)
    if not logger.handlers:
        logger.setLevel(logging.INFO)
        try:
            fh = logging.FileHandler(LOG_PATH, encoding="utf-8")
            fh.setFormatter(logging.Formatter("%(asctime)s [%(levelname)s] %(name)s: %(message)s"))
            logger.addHandler(fh)
        except OSError:
            pass
        if not getattr(sys, "frozen", False):
            sh = logging.StreamHandler()
            sh.setFormatter(logging.Formatter("[%(name)s] %(message)s"))
            logger.addHandler(sh)
    return logger


log = get_logger("studio")
