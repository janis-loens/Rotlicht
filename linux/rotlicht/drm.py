"""Asks the kernel how many entries the color ramps of a display controller have. Changes nothing."""

import ctypes
import os
from functools import lru_cache
from pathlib import Path

_CRTC = 0xCCCCCCCC


class _Properties(ctypes.Structure):
    _fields_ = [
        ("count", ctypes.c_uint32),
        ("ids", ctypes.POINTER(ctypes.c_uint32)),
        ("values", ctypes.POINTER(ctypes.c_uint64)),
    ]


class _Property(ctypes.Structure):
    # More fields follow, which are not needed here.
    _fields_ = [("id", ctypes.c_uint32), ("flags", ctypes.c_uint32), ("name", ctypes.c_char * 32)]


@lru_cache
def ramp_size(crtc):
    """None if the size is unknown, or if the controllers of two graphics cards with this id differ."""
    if crtc is None:
        return None
    try:
        library = ctypes.CDLL("libdrm.so.2")
    except OSError:
        return None
    library.drmModeObjectGetProperties.restype = ctypes.POINTER(_Properties)
    library.drmModeObjectGetProperties.argtypes = [ctypes.c_int, ctypes.c_uint32, ctypes.c_uint32]
    library.drmModeFreeObjectProperties.argtypes = [ctypes.POINTER(_Properties)]
    library.drmModeGetProperty.restype = ctypes.POINTER(_Property)
    library.drmModeGetProperty.argtypes = [ctypes.c_int, ctypes.c_uint32]
    library.drmModeFreeProperty.argtypes = [ctypes.POINTER(_Property)]
    sizes = set()
    for path in sorted(Path("/dev/dri").glob("card*")):
        try:
            card = os.open(path, os.O_RDWR | os.O_CLOEXEC)
        except OSError:
            continue
        try:
            sizes |= _sizes(library, card, crtc)
        finally:
            os.close(card)
    return sizes.pop() if len(sizes) == 1 and max(sizes) > 1 else None


def _sizes(library, card, crtc):
    """Empty if the card has no such controller, 0 if the controller has no ramps."""
    properties = library.drmModeObjectGetProperties(card, crtc, _CRTC)
    if not properties:
        return set()
    size = 0
    for index in range(properties.contents.count):
        entry = library.drmModeGetProperty(card, properties.contents.ids[index])
        if entry:
            if entry.contents.name == b"GAMMA_LUT_SIZE":
                size = properties.contents.values[index]
            library.drmModeFreeProperty(entry)
    library.drmModeFreeObjectProperties(properties)
    return {size}
