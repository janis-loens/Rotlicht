import CoreGraphics
import Foundation

/// Backlight of the built-in display. macOS has no public API for this,
/// so the functions come from the private DisplayServices framework.
/// All calls fail softly if a macOS update removes them.
enum Backlight {
    private typealias GetBrightness = @convention(c) (CGDirectDisplayID, UnsafeMutablePointer<Float>) -> Int32
    private typealias SetBrightness = @convention(c) (CGDirectDisplayID, Float) -> Int32
    private typealias GetAmbient = @convention(c) (CGDirectDisplayID, UnsafeMutablePointer<DarwinBoolean>) -> Int32

    private static let framework = dlopen(
        "/System/Library/PrivateFrameworks/DisplayServices.framework/DisplayServices", RTLD_LAZY
    )
    private static let getBrightness = symbol("DisplayServicesGetBrightness", as: GetBrightness.self)
    private static let setBrightness = symbol("DisplayServicesSetBrightness", as: SetBrightness.self)
    private static let getAmbient = symbol(
        "DisplayServicesAmbientLightCompensationEnabled", as: GetAmbient.self
    )

    private static func symbol<T>(_ name: String, as type: T.Type) -> T? {
        guard let framework, let address = dlsym(framework, name) else { return nil }
        return unsafeBitCast(address, to: type)
    }

    private static var builtInDisplay: CGDirectDisplayID? {
        GammaTable.activeDisplays().first { CGDisplayIsBuiltin($0) != 0 }
    }

    /// Position of the macOS brightness slider, 0...1. Nil if it cannot be read.
    static func level() -> Double? {
        guard let display = builtInDisplay, let getBrightness else { return nil }
        var value: Float = 0
        guard getBrightness(display, &value) == 0 else { return nil }
        return Double(value)
    }

    @discardableResult
    static func set(_ level: Double) -> Bool {
        guard let display = builtInDisplay, let setBrightness else { return false }
        return setBrightness(display, Float(min(max(level, 0), 1))) == 0
    }

    /// Whether macOS adjusts the backlight to the room. Nil if it cannot be read.
    static func isAutomatic() -> Bool? {
        guard let display = builtInDisplay, let getAmbient else { return nil }
        var value: DarwinBoolean = false
        guard getAmbient(display, &value) == 0 else { return nil }
        return value.boolValue
    }
}
