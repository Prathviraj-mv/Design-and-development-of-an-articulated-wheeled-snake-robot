"""Software-emulated neuromorphic vision for a conventional USB webcam."""

from .event_generator import Event, EventGenerator
from .neuromorphic_manager import NeuromorphicManager

__all__ = ["Event", "EventGenerator", "NeuromorphicManager"]
