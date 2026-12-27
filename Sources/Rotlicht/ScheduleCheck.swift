import Foundation

/// Checks the schedule without touching the screen.
enum ScheduleCheck {
    static func run() -> Int32 {
        var failures = 0
        func expect(_ name: String, _ actual: Double, _ expected: Double) {
            let ok = abs(actual - expected) < 0.01
            if !ok { failures += 1 }
            print("\(ok ? "ok  " : "FAIL") \(name): \(actual), expected \(expected)")
        }

        // 20:00 to 7:00, 60 minutes, 2500 K: a change of 4000 K.
        var plan = Schedule(isOn: true, eveningMinute: 1200, morningMinute: 420, transitionMinutes: 60, nightKelvin: 2500)
        expect("noon", plan.kelvin(atMinute: 720), 6500)
        expect("evening start", plan.kelvin(atMinute: 1200), 6500)
        expect("evening half", plan.kelvin(atMinute: 1230), 4500)
        expect("evening end", plan.kelvin(atMinute: 1260), 2500)
        expect("before midnight", plan.kelvin(atMinute: 1439.9), 2500)
        expect("after midnight", plan.kelvin(atMinute: 0), 2500)
        expect("morning start", plan.kelvin(atMinute: 420), 2500)
        expect("morning half", plan.kelvin(atMinute: 450), 4500)
        expect("morning end", plan.kelvin(atMinute: 480), 6500)

        plan.transitionMinutes = 0
        expect("no transition, evening", plan.kelvin(atMinute: 1200), 2500)
        expect("no transition, morning", plan.kelvin(atMinute: 420), 6500)

        // Night from 1:00 to 1:30, shorter than the transition.
        plan = Schedule(isOn: true, eveningMinute: 60, morningMinute: 90, transitionMinutes: 60, nightKelvin: 2500)
        expect("short night, half", plan.kelvin(atMinute: 75), 4500)
        expect("short night, end", plan.kelvin(atMinute: 90), 2500)

        plan.morningMinute = 60
        expect("equal times", plan.kelvin(atMinute: 60), 6500)

        var calendar = Calendar(identifier: .gregorian)
        calendar.timeZone = TimeZone(identifier: "Europe/Berlin")!
        plan = Schedule(isOn: true)
        func date(_ day: Int, _ hour: Int) -> Date {
            calendar.date(from: DateComponents(year: 2026, month: 12, day: day, hour: hour))!
        }
        for (name, start, end) in [
            ("next change by day", date(27, 12), date(27, 20)),
            ("next change at night", date(27, 23), date(28, 7)),
            ("next change at the change", date(27, 20), date(28, 7)),
        ] {
            let next = plan.nextChange(after: start, calendar: calendar)
            expect(name, next?.timeIntervalSince(end) ?? .infinity, 0)
        }

        print(failures == 0 ? "passed" : "\(failures) failed")
        return failures == 0 ? 0 : 1
    }
}
