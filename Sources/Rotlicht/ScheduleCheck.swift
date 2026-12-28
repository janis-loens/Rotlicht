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

        plan = Schedule(isOn: true, eveningMinute: 1200, morningMinute: 420, transitionMinutes: 60, dayKelvin: 5000, nightKelvin: 2500)
        expect("own day value, noon", plan.kelvin(atMinute: 720), 5000)
        expect("own day value, half of the evening", plan.kelvin(atMinute: 1230), 3750)
        expect("own day value, morning end", plan.kelvin(atMinute: 480), 5000)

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

        // In UTC, calculated with the library astral. All platforms check the same cases.
        let utc = ISO8601DateFormatter()
        for (year, month, day, latitude, longitude, rise, set) in [
            (2026, 12, 27, 52.52, 13.41, "2026-12-27T07:17:00Z", "2026-12-27T14:57:00Z"),
            (2026, 6, 21, 52.52, 13.41, "2026-06-21T02:43:00Z", "2026-06-21T19:32:00Z"),
            (2026, 3, 20, 50.78, 6.08, "2026-03-20T05:38:00Z", "2026-03-20T17:48:00Z"),
            (2026, 9, 30, 40.71, -74.01, "2026-09-30T10:51:00Z", "2026-09-30T22:39:00Z"),
            (2026, 12, 21, -33.87, 151.21, "2026-12-20T18:40:00Z", "2026-12-21T09:05:00Z"),
            (2027, 2, 10, 64.15, -21.94, "2027-02-10T09:40:00Z", "2027-02-10T17:44:00Z"),
            (2026, 7, 1, 1.35, 103.82, "2026-06-30T23:02:00Z", "2026-07-01T11:14:00Z"),
        ] {
            let times = Sun.times(on: DateComponents(year: year, month: month, day: day), latitude: latitude, longitude: longitude)
            for (name, actual, text) in [("sunrise", times?.rise, rise), ("sunset", times?.set, set)] {
                let minutes = (actual?.timeIntervalSince(utc.date(from: text)!) ?? .infinity) / 60
                expect("\(name) \(year)-\(month)-\(day), \(latitude)", abs(minutes) < 3 ? 0 : minutes, 0)
            }
        }
        let polarNight = Sun.times(on: DateComponents(year: 2026, month: 12, day: 21), latitude: 69.65, longitude: 18.96)
        expect("no sunrise in the polar night", polarNight == nil ? 0 : 1, 0)

        plan = Schedule(isOn: true, followsSun: true)
        let sunset = plan.nextChange(after: date(27, 12), calendar: calendar) ?? .distantPast
        expect("sunset in the time zone", abs(sunset.timeIntervalSince(date(27, 16))) < 360 ? 0 : 1, 0)
        expect("warm after sunset", plan.kelvin(at: sunset + 3600, calendar: calendar), 2700)
        plan.place = Places.search("aachen").first?.line
        let later = plan.nextChange(after: date(27, 12), calendar: calendar) ?? .distantPast
        expect("later sunset in the west", later.timeIntervalSince(sunset) > 1200 ? 0 : 1, 0)
        expect("search without accents", Places.search("koln").first?.german == "Köln" ? 0 : 1, 0)

        let labels = Places.search("Friedberg").map(\.label)
        expect("same names", labels.contains { $0.hasSuffix(" (Augsburg)") } ? 0 : 1, 0)

        let old = #"{"isOn":true,"eveningMinute":1290,"morningMinute":400,"transitionMinutes":30,"nightKelvin":2000}"#
        let loaded = try? JSONDecoder().decode(Schedule.self, from: Data(old.utf8))
        let kept = Schedule(isOn: true, eveningMinute: 1290, morningMinute: 400, transitionMinutes: 30, nightKelvin: 2000)
        expect("settings of version 1.1", loaded == kept ? 0 : 1, 0)
        let stored = (try? JSONEncoder().encode(plan)).flatMap { try? JSONDecoder().decode(Schedule.self, from: $0) }
        expect("stored city", stored == plan ? 0 : 1, 0)

        print(failures == 0 ? "passed" : "\(failures) failed")
        return failures == 0 ? 0 : 1
    }
}
