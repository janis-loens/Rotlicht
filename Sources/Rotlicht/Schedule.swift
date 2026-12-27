import Foundation

/// Daily warmth schedule. Times are minutes after midnight, in local time.
struct Schedule: Codable, Equatable {
    static let dayKelvin = 6500.0
    static let transitions = [0, 15, 30, 60, 90, 120]

    var isOn = false
    var eveningMinute = 20 * 60
    var morningMinute = 7 * 60
    /// Length of the change after each of the two times.
    var transitionMinutes = 60
    var nightKelvin = 2700.0

    func kelvin(at date: Date, calendar: Calendar = .current) -> Double {
        let time = calendar.dateComponents([.hour, .minute, .second], from: date)
        let minute = Double((time.hour ?? 0) * 60 + (time.minute ?? 0)) + Double(time.second ?? 0) / 60
        return kelvin(atMinute: minute)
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

        return Self.dayKelvin + (nightKelvin - Self.dayKelvin) * nightShare
    }

    /// Start of the next evening or morning change.
    func nextChange(after date: Date, calendar: Calendar = .current) -> Date? {
        [eveningMinute, morningMinute].compactMap { minute in
            calendar.nextDate(
                after: date,
                matching: DateComponents(hour: minute / 60, minute: minute % 60, second: 0),
                matchingPolicy: .nextTime
            )
        }.min()
    }

    /// Minutes forward on the clock, 0..<1440.
    private static func minutes(from start: Double, to end: Double) -> Double {
        let difference = (end - start).truncatingRemainder(dividingBy: 1440)
        return difference < 0 ? difference + 1440 : difference
    }
}
