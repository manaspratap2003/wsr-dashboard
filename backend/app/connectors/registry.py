from .base import ConnectorRegistry
from .azure import AzureDevOpsConnector


def build_registry() -> ConnectorRegistry:
    registry = ConnectorRegistry()
    registry.register('ado', AzureDevOpsConnector())
    return registry
