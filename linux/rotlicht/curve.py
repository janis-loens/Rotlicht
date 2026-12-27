"""Per-channel factors for the display ramp. Same values as FilterCurve.swift."""

WARMTH_RANGE = (500.0, 6500.0)
# The lower limit keeps the screen readable, so that the filter can always be turned back up.
BRIGHTNESS_RANGE = (0.10, 1.0)

# Kelvin, green, blue. Red is always 1.
ANCHORS = [
    (500, 0.000, 0.000),
    (800, 0.211, 0.000),
    (900, 0.263, 0.000),
    (1000, 0.311, 0.000),
    (1200, 0.394, 0.034),
    (1500, 0.494, 0.122),
    (1700, 0.549, 0.175),
    (1900, 0.596, 0.228),
    (2300, 0.674, 0.329),
    (2700, 0.736, 0.424),
    (3600, 0.838, 0.609),
    (5000, 0.936, 0.830),
    (6500, 1.000, 1.000),
]


def clamp(value, limits):
    return min(max(value, limits[0]), limits[1])


def gains(kelvin, brightness):
    """Factors for red, green and blue, applied to the encoded output values."""
    k = clamp(kelvin, WARMTH_RANGE)
    b = clamp(brightness, BRIGHTNESS_RANGE)
    for lower, upper in zip(ANCHORS, ANCHORS[1:]):
        if k <= upper[0]:
            break
    t = (k - lower[0]) / (upper[0] - lower[0])
    green = lower[1] + t * (upper[1] - lower[1])
    blue = lower[2] + t * (upper[2] - lower[2])
    return (b, b * green, b * blue)


def ramp(size, gain):
    """Straight 16-bit ramp with `size` entries, scaled by `gain`."""
    return [round(65535 * gain * i / (size - 1)) for i in range(size)]
