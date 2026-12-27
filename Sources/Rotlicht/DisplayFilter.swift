import AppKit
import Combine

/// Applies warmth and brightness to all active displays. Use on the main thread only.
final class DisplayFilter: ObservableObject {
    static let shared = DisplayFilter()

    private enum Key {
        static let isEnabled = "isEnabled"
        static let kelvin = "kelvin"
        static let brightness = "brightness"
        static let isFlickerFree = "isFlickerFree"
        static let schedule = "schedule"
        static let manualUntil = "manualUntil"
        /// Exists only while the app holds the backlight at 100 %. It survives a crash.
        static let originalBacklight = "originalBacklight"
    }

    @Published var isEnabled: Bool {
        didSet {
            guard isEnabled != oldValue else { return }
            defaults.set(isEnabled, forKey: Key.isEnabled)
            applyState()
        }
    }

    /// Current warmth. Set by hand with `setKelvin(_:)`, otherwise by the schedule.
    @Published private(set) var kelvin: Double {
        didSet {
            if isEnabled { updateCurve() }
        }
    }

    @Published var schedule: Schedule {
        didSet {
            guard schedule != oldValue else { return }
            if let data = try? JSONEncoder().encode(schedule) {
                defaults.set(data, forKey: Key.schedule)
            }
            // A changed plan takes effect at once.
            resumeSchedule()
            // Without the schedule, the warmth it set last stays, also after a restart.
            defaults.set(kelvin, forKey: Key.kelvin)
        }
    }

    /// End of a manual setting while the schedule is on. Nil if the schedule is in control.
    @Published private(set) var manualUntil: Date? {
        didSet { defaults.set(manualUntil, forKey: Key.manualUntil) }
    }

    @Published var brightness: Double {
        didSet {
            defaults.set(brightness, forKey: Key.brightness)
            updateCurve()
        }
    }

    @Published private(set) var isFlickerFree: Bool
    /// True if macOS changes the backlight on its own, which works against Flicker-Free.
    @Published private(set) var hasAutomaticBacklight = false

    let canControlBacklight = Backlight.level() != nil

    private let defaults: UserDefaults
    /// Unfiltered curves. Gains are always applied to these, never to an already filtered table.
    private var baseTables: [CGDirectDisplayID: GammaTable] = [:]
    private var watchdog: Timer?
    private var observers: [NSObjectProtocol] = []

    private var originalBacklight: Double? {
        get { defaults.object(forKey: Key.originalBacklight) as? Double }
        set { defaults.set(newValue, forKey: Key.originalBacklight) }
    }

    private init(defaults: UserDefaults = .standard) {
        self.defaults = defaults
        defaults.register(defaults: [
            Key.isEnabled: true,
            Key.kelvin: 2700.0,
            Key.brightness: 1.0,
            Key.isFlickerFree: false,
        ])
        _isEnabled = Published(initialValue: defaults.bool(forKey: Key.isEnabled))
        _kelvin = Published(initialValue: defaults.double(forKey: Key.kelvin))
        _brightness = Published(initialValue: defaults.double(forKey: Key.brightness))
        _isFlickerFree = Published(initialValue: defaults.bool(forKey: Key.isFlickerFree))
        let schedule = defaults.data(forKey: Key.schedule)
            .flatMap { try? JSONDecoder().decode(Schedule.self, from: $0) }
        _schedule = Published(initialValue: schedule ?? Schedule())
        _manualUntil = Published(initialValue: defaults.object(forKey: Key.manualUntil) as? Date)
    }

    func start() {
        guard watchdog == nil else { return }
        followSchedule()
        reload()

        observers.append(NotificationCenter.default.addObserver(
            forName: NSApplication.didChangeScreenParametersNotification, object: nil, queue: .main
        ) { [weak self] _ in self?.reload() })
        observers.append(NSWorkspace.shared.notificationCenter.addObserver(
            forName: NSWorkspace.didWakeNotification, object: nil, queue: .main
        ) { [weak self] _ in
            self?.followSchedule()
            self?.applyState()
        })

        // macOS can replace the table without a notification, so check it regularly.
        let timer = Timer(timeInterval: 2, repeats: true) { [weak self] _ in
            self?.followSchedule()
            self?.reapplyIfReplaced()
        }
        timer.tolerance = 0.5
        RunLoop.main.add(timer, forMode: .common)
        watchdog = timer
    }

    func stop() {
        watchdog?.invalidate()
        watchdog = nil
        releaseBacklight()
        CGDisplayRestoreColorSyncSettings()
    }

    /// Sets the warmth by hand. With a schedule, it stays until the next evening or morning change.
    func setKelvin(_ value: Double) {
        kelvin = value
        defaults.set(value, forKey: Key.kelvin)
        if schedule.isOn {
            manualUntil = schedule.nextChange(after: Date())
        }
    }

    func resumeSchedule() {
        manualUntil = nil
        followSchedule()
    }

    private func followSchedule(now: Date = Date()) {
        guard schedule.isOn else { return }
        if let end = manualUntil {
            guard now >= end else { return }
            manualUntil = nil
        }
        let target = schedule.kelvin(at: now)
        if abs(target - kelvin) >= 0.5 {
            kelvin = target
        }
    }

    /// Switches between dimming with the backlight and dimming with the color curve only.
    /// The visible brightness stays about the same, because the slider takes over the backlight level.
    func setFlickerFree(_ isOn: Bool) {
        guard isOn != isFlickerFree, isEnabled else { return }
        let range = FilterCurve.brightnessRange

        if isOn {
            guard let level = Backlight.level() else { return }
            isFlickerFree = true
            brightness = max(brightness * level, range.lowerBound)
            holdBacklight()
        } else {
            let level = originalBacklight ?? 1
            isFlickerFree = false
            releaseBacklight()
            brightness = level > 0 ? min(brightness / level, range.upperBound) : range.upperBound
        }
        defaults.set(isFlickerFree, forKey: Key.isFlickerFree)
    }

    func refreshAutomaticBacklight() {
        hasAutomaticBacklight = Backlight.isAutomatic() ?? false
    }

    private func reload() {
        CGDisplayRestoreColorSyncSettings()
        baseTables = [:]
        for display in GammaTable.activeDisplays() {
            baseTables[display] = GammaTable.read(from: display)
        }
        applyState()
    }

    /// The order matters: the backlight must never be at 100 % without the dimmed curve.
    private func applyState() {
        if isEnabled && isFlickerFree {
            updateCurve()
            holdBacklight()
        } else {
            releaseBacklight()
            updateCurve()
        }
    }

    private func holdBacklight() {
        guard let level = Backlight.level() else { return }
        if originalBacklight == nil {
            originalBacklight = level
        }
        if level < 0.99 {
            Backlight.set(1)
        }
    }

    private func releaseBacklight() {
        guard let level = originalBacklight else { return }
        // Keep the stored level if this fails, for example with the lid closed.
        if Backlight.set(level) {
            originalBacklight = nil
        }
    }

    private func updateCurve() {
        guard isEnabled else {
            CGDisplayRestoreColorSyncSettings()
            return
        }
        let gains = FilterCurve.gains(kelvin: kelvin, brightness: brightness)
        for (display, base) in baseTables {
            base.applying(gains).write(to: display)
        }
    }

    private func reapplyIfReplaced() {
        guard isEnabled else { return }
        let gains = FilterCurve.gains(kelvin: kelvin, brightness: brightness)
        for (display, base) in baseTables {
            let expected = base.applying(gains)
            guard let actual = GammaTable.read(from: display) else { continue }
            if actual.maxDifference(to: expected) > 0.01 {
                expected.write(to: display)
            }
        }
        if isFlickerFree {
            holdBacklight()
        }
    }
}
