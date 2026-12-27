import Foundation

/// Sunrise and sunset, calculated from date and position. Accurate to about two minutes.
enum Sun {
    /// Returns nil if the sun does not rise or not set on that day.
    /// Only year, month and day of `day` count.
    static func times(on day: DateComponents, latitude: Double, longitude: Double) -> (rise: Date, set: Date)? {
        var calendar = Calendar(identifier: .gregorian)
        calendar.timeZone = TimeZone(secondsFromGMT: 0)!
        let start = calendar.date(from: DateComponents(year: 2000, month: 1, day: 1, hour: 12))!
        guard let date = calendar.date(
            from: DateComponents(year: day.year, month: day.month, day: day.day, hour: 12)
        ) else { return nil }

        let noon = date.timeIntervalSince(start) / 86400 - longitude / 360
        let anomaly = radians((357.5291 + 0.98560028 * noon).truncatingRemainder(dividingBy: 360))
        let center = 1.9148 * sin(anomaly) + 0.02 * sin(2 * anomaly) + 0.0003 * sin(3 * anomaly)
        let ecliptic = anomaly + radians(center + 180 + 102.9372)
        let transit = noon + 0.0053 * sin(anomaly) - 0.0069 * sin(2 * ecliptic)
        let declination = asin(sin(ecliptic) * sin(radians(23.4397)))
        // The upper edge of the sun at the horizon, with the refraction of the air.
        let height = sin(radians(-0.833))
        let position = radians(latitude)
        let cosine = (height - sin(position) * sin(declination)) / max(cos(position) * cos(declination), 1e-9)
        guard cosine > -1, cosine < 1 else { return nil }
        let halfDay = acos(cosine) / (2 * .pi)
        return (
            start.addingTimeInterval((transit - halfDay) * 86400),
            start.addingTimeInterval((transit + halfDay) * 86400)
        )
    }

    private static func radians(_ degrees: Double) -> Double { degrees * .pi / 180 }
}
