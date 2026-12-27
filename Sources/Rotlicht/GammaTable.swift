import CoreGraphics

/// The color curve of one display, as the window server stores it.
struct GammaTable {
    var red: [CGGammaValue]
    var green: [CGGammaValue]
    var blue: [CGGammaValue]

    static func read(from display: CGDirectDisplayID) -> GammaTable? {
        let capacity = CGDisplayGammaTableCapacity(display)
        guard capacity > 0 else { return nil }

        var red = [CGGammaValue](repeating: 0, count: Int(capacity))
        var green = red
        var blue = red
        var count: UInt32 = 0
        let result = CGGetDisplayTransferByTable(display, capacity, &red, &green, &blue, &count)
        guard result == .success, count > 0 else { return nil }

        let n = Int(count)
        return GammaTable(
            red: Array(red.prefix(n)),
            green: Array(green.prefix(n)),
            blue: Array(blue.prefix(n))
        )
    }

    @discardableResult
    func write(to display: CGDirectDisplayID) -> CGError {
        CGSetDisplayTransferByTable(display, UInt32(red.count), red, green, blue)
    }

    func applying(_ gains: ChannelGains) -> GammaTable {
        GammaTable(
            red: red.map { $0 * CGGammaValue(gains.red) },
            green: green.map { $0 * CGGammaValue(gains.green) },
            blue: blue.map { $0 * CGGammaValue(gains.blue) }
        )
    }

    /// Largest difference between two tables. Infinite if their sizes differ.
    func maxDifference(to other: GammaTable) -> Float {
        guard red.count == other.red.count else { return .infinity }
        let pairs = [(red, other.red), (green, other.green), (blue, other.blue)]
        return pairs.flatMap { zip($0, $1).map { abs($0 - $1) } }.max() ?? 0
    }

    static func activeDisplays() -> [CGDirectDisplayID] {
        var count: UInt32 = 0
        guard CGGetActiveDisplayList(0, nil, &count) == .success, count > 0 else { return [] }
        var displays = [CGDirectDisplayID](repeating: 0, count: Int(count))
        guard CGGetActiveDisplayList(count, &displays, &count) == .success else { return [] }
        return Array(displays.prefix(Int(count)))
    }
}
