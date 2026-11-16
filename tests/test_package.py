import importlib

SUBPACKAGES = [
    "agentvar.serving",
    "agentvar.agent",
    "agentvar.env",
    "agentvar.env.tasks",
    "agentvar.runner",
    "agentvar.tracelog",
    "agentvar.analysis.confirmatory",
    "agentvar.analysis.exploratory",
    "agentvar.reports",
]


def test_subpackages_import():
    for name in SUBPACKAGES:
        importlib.import_module(name)
