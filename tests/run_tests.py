"""
Stdlib-only test runner for environments where pytest isn't installed.

Usage:  python3 tests/run_tests.py
"""

import sys, os, traceback

# Project root on path so the test modules can import models, decision, etc.
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)
sys.path.insert(0, HERE)

import test_decision
import test_verifier

passed = 0
failed = 0
modules = [test_decision, test_verifier]

# Run from project root so paths to policy_terms.json etc. resolve
os.chdir(ROOT)

for mod in modules:
    for name in sorted(dir(mod)):
        if not name.startswith("test_"):
            continue
        fn = getattr(mod, name)
        if not callable(fn):
            continue
        try:
            fn()
            print(f"  PASS  {mod.__name__}::{name}")
            passed += 1
        except Exception as e:
            print(f"  FAIL  {mod.__name__}::{name}  -  {e}")
            traceback.print_exc()
            failed += 1

print()
print(f"{passed} passed, {failed} failed")
sys.exit(0 if failed == 0 else 1)
