import Foundation

/// Per-channel factors, applied to the encoded (gamma 2.2) output values of the display table.
struct ChannelGains: Equatable {
    var red: Double
    var green: Double
    var blue: Double
}

enum FilterCurve {
    static let warmthRange: ClosedRange<Double> = 500...6500
    /// The lower limit keeps the screen readable, so that the filter can always be turned back up.
    static let brightnessRange: ClosedRange<Double> = 0.10...1.0

    /// Blackbody colors in Display P3, relative to 6500 K, encoded with gamma 2.2.
    /// Below 800 K blackbody colors barely change on a display, so green runs
    /// linearly to zero there and 500 K is pure red.
    private static let anchors: [(kelvin: Double, green: Double, blue: Double)] = [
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

    static func gains(kelvin: Double, brightness: Double) -> ChannelGains {
        let k = min(max(kelvin, warmthRange.lowerBound), warmthRange.upperBound)
        let b = min(max(brightness, brightnessRange.lowerBound), brightnessRange.upperBound)

        let upperIndex = max(1, anchors.firstIndex { $0.kelvin >= k } ?? anchors.count - 1)
        let lower = anchors[upperIndex - 1]
        let upper = anchors[upperIndex]
        let t = (k - lower.kelvin) / (upper.kelvin - lower.kelvin)

        return ChannelGains(
            red: b,
            green: b * (lower.green + t * (upper.green - lower.green)),
            blue: b * (lower.blue + t * (upper.blue - lower.blue))
        )
    }
}
