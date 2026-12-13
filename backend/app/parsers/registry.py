"""Chooses the parser for a statement.

A parser for a specific institution wins over the general readers. Those parsers are
found automatically: any module in institutions/ is picked up.

Modules and classes whose name starts with an underscore are skipped, which is how
_template.py and shared base classes stay out of the list.
"""

import importlib
import inspect
import pkgutil
from functools import cache

from app.parsers import institutions
from app.parsers.base import ParseError, StatementDocument, StatementParser
from app.parsers.general import GENERAL_PARSERS


@cache
def institution_parsers() -> tuple[StatementParser, ...]:
    parsers = []
    for module_info in pkgutil.iter_modules(institutions.__path__):
        if module_info.name.startswith("_"):
            continue
        module = importlib.import_module(f"{institutions.__name__}.{module_info.name}")
        for name, cls in inspect.getmembers(module, inspect.isclass):
            defined_here = cls.__module__ == module.__name__
            if defined_here and issubclass(cls, StatementParser) and not name.startswith("_"):
                parsers.append(cls())
    return tuple(parsers)


def find_parser(document: StatementDocument) -> StatementParser | None:
    """Return the parser to use, or None if this does not look like a statement."""
    matching = [parser for parser in institution_parsers() if parser.matches(document)]
    if len(matching) > 1:
        names = ", ".join(type(parser).__name__ for parser in matching)
        raise ParseError(f"More than one parser matches this statement: {names}")
    if matching:
        return matching[0]
    return next((parser for parser in GENERAL_PARSERS if parser.matches(document)), None)
