# BankAgent Engine Operator SDK - Operator Registry

from typing import Type, Dict, List, Optional
import logging

from .base_operator import BaseOperator

logger = logging.getLogger(__name__)

# Global operator registry
_OPERATORS: Dict[str, Type[BaseOperator]] = {}


def register_operator(cls: Type[BaseOperator]) -> Type[BaseOperator]:
    """
    Decorator to register an operator in the global registry.

    Usage:
        @register_operator
        class MyOperator(BaseOperator):
            name = "MyOperator"
            ...

    Args:
        cls: Operator class to register

    Returns:
        The same class (after registration)
    """
    if not cls.name:
        raise ValueError(f"Operator {cls.__name__} must have a 'name' attribute")

    if cls.name in _OPERATORS:
        logger.warning(f"Operator {cls.name} is already registered. Overwriting.")

    _OPERATORS[cls.name] = cls
    logger.info(f"✅ Operator registered: {cls.name} v{cls.version}")

    return cls


def get_operator(name: str) -> Optional[Type[BaseOperator]]:
    """
    Get an operator class by name.

    Args:
        name: Operator name

    Returns:
        Operator class or None if not found
    """
    return _OPERATORS.get(name)


def list_operators() -> List[str]:
    """
    List all registered operator names.

    Returns:
        List of operator names
    """
    return list(_OPERATORS.keys())


def create_operator(name: str) -> Optional[BaseOperator]:
    """
    Create an instance of an operator by name.

    Args:
        name: Operator name

    Returns:
        Operator instance or None if not found
    """
    cls = get_operator(name)
    if cls:
        return cls()
    return None


def get_operator_info(name: str) -> Optional[Dict[str, str]]:
    """
    Get information about an operator.

    Args:
        name: Operator name

    Returns:
        Dict with operator info or None if not found
    """
    cls = get_operator(name)
    if cls:
        return {
            "name": cls.name,
            "version": cls.version,
            "description": getattr(cls, "description", ""),
        }
    return None


def list_operators_info() -> List[Dict[str, str]]:
    """
    List information about all registered operators.

    Returns:
        List of operator info dicts
    """
    return [get_operator_info(name) for name in list_operators()]  # type: ignore
