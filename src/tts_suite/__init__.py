"""TTS-Suite: the engine layer for text-to-speech (engines, post-processing, container control)."""

from importlib.metadata import version

# The one source is `[project].version` of pyproject.toml; the installed package carries it.
__version__ = version("tts-suite")
