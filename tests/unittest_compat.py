"""Run plain function-style tests under ``unittest discover``.

CI and local verification run ``python -m unittest discover -s tests -p "test_*.py"``
and ``pytest`` is not a project dependency. unittest only collects TestCase
subclasses, so test modules that define module-level ``test_*`` functions reported
zero tests and never executed. Import ``load_tests_for`` at the end of such a
module to register those functions as FunctionTestCase entries:

    from unittest_compat import load_tests_for
    load_tests = load_tests_for(globals())

``raises`` is the small subset of ``pytest.raises`` those tests rely on.
"""
import re
import unittest
from contextlib import AbstractContextManager


class raises(AbstractContextManager):
    """Minimal ``pytest.raises`` equivalent supporting ``match=``."""

    def __init__(self, expected, match=None):
        self.expected = expected
        self.match = match
        self.value = None

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        if exc_type is None:
            raise AssertionError(f"DID NOT RAISE {self.expected!r}")
        if not issubclass(exc_type, self.expected):
            return False
        if self.match is not None and re.search(self.match, str(exc)) is None:
            raise AssertionError(f"pattern {self.match!r} does not match {str(exc)!r}")
        self.value = exc
        return True


def load_tests_for(namespace):
    """Build a ``load_tests`` hook that collects plain ``test_*`` functions."""

    def load_tests(loader, standard_tests, pattern):
        suite = unittest.TestSuite()
        suite.addTests(standard_tests)
        for name, value in sorted(namespace.items()):
            if name.startswith("test_") and callable(value) and not isinstance(value, type):
                suite.addTest(unittest.FunctionTestCase(value, description=name))
        return suite

    return load_tests
