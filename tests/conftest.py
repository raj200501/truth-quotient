"""With TQ_FAIL_ON_SKIP=1 a skipped test fails the run.

CI's full-suite job sets it: every tool the tests need (Lean, TLC, Hypothesis, several Python versions) is installed
there, so a skip means that setup broke, and a proof test that quietly stops running looks like a pass."""
import os

import pytest


def _skipped(config):
    reporter = config.pluginmanager.get_plugin("terminalreporter")
    if os.environ.get("TQ_FAIL_ON_SKIP") != "1" or reporter is None:
        return 0
    return len(reporter.stats.get("skipped", []))      # whole modules skipped at collection are in here too


@pytest.hookimpl(tryfirst=True)
def pytest_sessionfinish(session, exitstatus):
    if _skipped(session.config) and exitstatus in (pytest.ExitCode.OK, pytest.ExitCode.NO_TESTS_COLLECTED):
        session.exitstatus = pytest.ExitCode.TESTS_FAILED


def pytest_terminal_summary(terminalreporter, config):
    count = _skipped(config)
    if count:
        terminalreporter.write_line(f"TQ_FAIL_ON_SKIP is set and {count} skipped: the run fails (-rs lists why).", red=True)


def pytest_configure(config):
    config.addinivalue_line("markers", "root: needs root (the sandbox's network and mount namespaces); CI runs these in a "
                                       "step of their own, as root, and leaves them out of the step that runs as a user")
