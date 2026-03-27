
from typing import Any, Generic, TypeVar
from abc import ABC, abstractmethod

T = TypeVar("T")


class BaseAction(Generic[T], ABC):

    @abstractmethod
    def execute(self, *args, **kwargs) -> T:
        pass

