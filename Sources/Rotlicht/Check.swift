import CoreGraphics
import Foundation

/// Sets a few curves, reads them back and restores the original.
/// This only proves that macOS stored the curve. Whether the picture changes has to be seen.
enum Check {
    static func run() -> Int32 {
        CGDisplayRestoreColorSyncSettings()
        defer { CGDisplayRestoreColorSyncSettings() }

        var passed = true
        let displays = GammaTable.activeDisplays()
        guard !displays.isEmpty else {
            print("FAIL: no active display")
            return 1
        }

        for display in displays {
            guard let base = GammaTable.read(from: display) else {
                print("FAIL: display \(display): cannot read the table")
                passed = false
                continue
            }
            print("display \(display), built-in: \(CGDisplayIsBuiltin(display) != 0), entries: \(base.red.count)")

            for (kelvin, brightness) in [(2700.0, 1.0), (500.0, 1.0), (500.0, 0.1), (6500.0, 0.1)] {
                let expected = base.applying(FilterCurve.gains(kelvin: kelvin, brightness: brightness))
                let result = expected.write(to: display)
                Thread.sleep(forTimeInterval: 1)
                let difference = GammaTable.read(from: display)?.maxDifference(to: expected) ?? .infinity
                let ok = result == .success && difference < 0.01
                passed = passed && ok
                print("\(ok ? "ok  " : "FAIL") \(Int(kelvin)) K, \(Int(brightness * 100)) %: result \(result.rawValue), max difference \(difference)")
            }

            CGDisplayRestoreColorSyncSettings()
            Thread.sleep(forTimeInterval: 1)
            let difference = GammaTable.read(from: display)?.maxDifference(to: base) ?? .infinity
            let ok = difference < 0.01
            passed = passed && ok
            print("\(ok ? "ok  " : "FAIL") restore: max difference \(difference)")
        }
        return checkBacklight() && passed ? 0 : 1
    }

    /// Raises the backlight to 100 % for a moment and puts it back.
    private static func checkBacklight() -> Bool {
        guard let original = Backlight.level() else {
            print("FAIL: cannot read the backlight")
            return false
        }
        let automatic = Backlight.isAutomatic().map { "\($0)" } ?? "unknown"
        print("backlight \(original), automatic: \(automatic)")

        let raised = Backlight.set(1)
        Thread.sleep(forTimeInterval: 1)
        let high = Backlight.level() ?? -1
        let restored = Backlight.set(original)
        Thread.sleep(forTimeInterval: 1)
        let end = Backlight.level() ?? -1

        let ok = raised && high > 0.98 && restored && abs(end - original) < 0.05
        print("\(ok ? "ok  " : "FAIL") backlight: raised to \(high), restored to \(end)")
        return ok
    }
}
