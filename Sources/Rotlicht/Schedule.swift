import Foundation

/// Daily warmth schedule. Times are minutes after midnight, in local time.
struct Schedule: Codable, Equatable {
    static let transitions = [0, 15, 30, 60, 90, 120]

    var isOn = false
    var eveningMinute = 20 * 60
    var morningMinute = 7 * 60
    /// Length of the change after each of the two times.
    var transitionMinutes = 60
    var dayKelvin = 6500.0
    var nightKelvin = 2700.0
    /// Uses sunset and sunrise instead of the two times.
    var followsSun = false
    /// Stored line of the city. Nil takes the main city of the time zone.
    var place: String?

    func usedPlace(in zone: TimeZone = .current) -> Place? {
        place.flatMap(Place.init) ?? Places.of(zone)
    }

    /// Sunset and sunrise on this date, or nil if there are none.
    func sunMinutes(on date: Date, calendar: Calendar = .current) -> (evening: Int, morning: Int)? {
        guard let place = usedPlace(in: calendar.timeZone), let times = Sun.times(
            on: calendar.dateComponents([.year, .month, .day], from: date),
            latitude: place.latitude, longitude: place.longitude
        ) else { return nil }
        func minute(_ date: Date) -> Int {
            let time = calendar.dateComponents([.hour, .minute], from: date)
            return (time.hour ?? 0) * 60 + (time.minute ?? 0)
        }
        return (minute(times.set), minute(times.rise))
    }

    /// The schedule with the times of this date. Without sunset or sunrise, the fixed times apply.
    private func onDay(of date: Date, calendar: Calendar) -> Schedule {
        guard followsSun, let minutes = sunMinutes(on: date, calendar: calendar) else { return self }
        var plan = self
        (plan.eveningMinute, plan.morningMinute) = minutes
        return plan
    }

    func kelvin(at date: Date, calendar: Calendar = .current) -> Double {
        let time = calendar.dateComponents([.hour, .minute, .second], from: date)
        let minute = Double((time.hour ?? 0) * 60 + (time.minute ?? 0)) + Double(time.second ?? 0) / 60
        return onDay(of: date, calendar: calendar).kelvin(atMinute: minute)
    }

    func kelvin(atMinute minute: Double) -> Double {
        let nightLength = Self.minutes(from: Double(eveningMinute), to: Double(morningMinute))
        let dayLength = 1440 - nightLength
        // Keeps each change complete before the next one starts.
        let transition = min(Double(transitionMinutes), nightLength, dayLength)

        let sinceEvening = Self.minutes(from: Double(eveningMinute), to: minute)
        let isNight = sinceEvening < nightLength
        let elapsed = isNight ? sinceEvening : sinceEvening - nightLength
        let progress = transition > 0 ? min(elapsed / transition, 1) : 1
        let nightShare = isNight ? progress : 1 - progress

        return dayKelvin + (nightKelvin - dayKelvin) * nightShare
    }

    /// Start of the next evening or morning change.
    func nextChange(after date: Date, calendar: Calendar = .current) -> Date? {
        let today = calendar.startOfDay(for: date)
        return [0, 1].flatMap { offset -> [Date] in
            guard let day = calendar.date(byAdding: .day, value: offset, to: today) else { return [] }
            let plan = onDay(of: day, calendar: calendar)
            return [plan.eveningMinute, plan.morningMinute].compactMap {
                calendar.date(bySettingHour: $0 / 60, minute: $0 % 60, second: 0, of: day)
            }
        }.filter { $0 > date }.min()
    }

    /// Minutes forward on the clock, 0..<1440.
    private static func minutes(from start: Double, to end: Double) -> Double {
        let difference = (end - start).truncatingRemainder(dividingBy: 1440)
        return difference < 0 ? difference + 1440 : difference
    }
}

// In an extension, so that the initializer with all values stays.
extension Schedule {
    /// Settings of older versions do not have all values.
    init(from decoder: Decoder) throws {
        let values = try decoder.container(keyedBy: CodingKeys.self)
        self.init()
        isOn = try values.decodeIfPresent(Bool.self, forKey: .isOn) ?? isOn
        eveningMinute = try values.decodeIfPresent(Int.self, forKey: .eveningMinute) ?? eveningMinute
        morningMinute = try values.decodeIfPresent(Int.self, forKey: .morningMinute) ?? morningMinute
        transitionMinutes = try values.decodeIfPresent(Int.self, forKey: .transitionMinutes) ?? transitionMinutes
        dayKelvin = try values.decodeIfPresent(Double.self, forKey: .dayKelvin) ?? dayKelvin
        nightKelvin = try values.decodeIfPresent(Double.self, forKey: .nightKelvin) ?? nightKelvin
        followsSun = try values.decodeIfPresent(Bool.self, forKey: .followsSun) ?? followsSun
        place = try values.decodeIfPresent(String.self, forKey: .place)
    }
}
