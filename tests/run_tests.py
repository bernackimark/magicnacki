"""This script runs the entire test suite and groups errors by exception type.  Ex:

NotImplementedError (2 tests)
  - tests.test_cards_b.TestCardsB.test_badlands
  - tests.test_cards_f.TestCardsF.test_false_orders

RecursionError (2 tests)
  - tests.test_cards_g.TestCardsG.test_ghazban_ogre
  - tests.test_cards_h.TestCardsH.test_hazezon_tamar

TypeError (1 tests)
  - tests.test_cards_l.TestCardsL.test_land_tax
"""

import unittest
from collections import defaultdict


class GroupedTestResult(unittest.TextTestResult):

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.by_exception = defaultdict(list)

    def addFailure(self, test, err):
        unittest.TestResult.addFailure(self, test, err)
        self.by_exception[err[0].__name__].append(test.id())

    def addError(self, test, err):
        unittest.TestResult.addError(self, test, err)
        self.by_exception[err[0].__name__].append(test.id())

    def printErrors(self):
        # Intentionally suppress individual tracebacks.
        pass

    def stopTestRun(self):
        super().stopTestRun()

        self.stream.writeln("\n\n========== TEST SUMMARY BY EXCEPTION ==========")

        if not self.by_exception:
            self.stream.writeln("All tests passed!")
            return

        for exception, tests in sorted(self.by_exception.items()):
            self.stream.writeln(f"\n{exception} ({len(tests)} tests)")

            for test in tests:
                self.stream.writeln(f"  - {test}")

        self.stream.writeln("\n==============================================")


if __name__ == "__main__":
    suite = unittest.defaultTestLoader.discover(start_dir="tests", pattern="test*.py")
    runner = unittest.TextTestRunner(verbosity=2, resultclass=GroupedTestResult)
    runner.run(suite)
