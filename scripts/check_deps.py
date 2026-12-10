# -*- coding: utf-8 -*-
import importlib

mods = ["playwright", "fastapi", "uvicorn", "httpx", "jinja2", "pytest", "pydantic"]
for m in mods:
    try:
        mod = importlib.import_module(m)
        print("%-12s OK   %s" % (m, getattr(mod, "__version__", "")))
    except Exception as e:
        print("%-12s MISSING  %s" % (m, e))
