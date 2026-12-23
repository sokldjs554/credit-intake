"""Same OCR engine and scale as stage 60, scheduled using the short reading."""

from .policy import needs_wide
from stage60.reading import reread


def selective(pdf, texts):
    return reread(pdf, texts, select=needs_wide)
