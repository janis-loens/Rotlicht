import Foundation

/// A city with its position. One line of the files in the folder `places`.
struct Place: Equatable {
    let english: String
    let german: String
    let region: String
    let latitude: Double
    let longitude: Double

    var name: String { tr(english, german) }

    /// Name with country, such as "Friedberg, Germany (Augsburg)".
    var label: String {
        let code = String(region.prefix(2))
        return "\(name), \(Places.countryName(code) ?? code)\(region.dropFirst(2))"
    }

    /// The form in which the settings store a place.
    var line: String {
        let position = [latitude, longitude].map { String(format: "%.2f", locale: Locale(identifier: "en_US_POSIX"), $0) }
        return ([english, german, region] + position).joined(separator: "\t")
    }

    /// Returns nil for everything that is not a place.
    init?(line: String) {
        let parts = line.components(separatedBy: "\t")
        guard parts.count == 5, let latitude = Double(parts[3]), let longitude = Double(parts[4]),
              abs(latitude) <= 90, abs(longitude) <= 180
        else { return nil }
        (english, german, region) = (parts[0], parts[1], parts[2])
        (self.latitude, self.longitude) = (latitude, longitude)
    }
}

/// The cities that the app knows, and the main cities of the time zones.
enum Places {
    private static let cities = lines(of: "cities").compactMap(Place.init).map { place in
        (english: simplify(place.english), german: simplify(place.german), place: place)
    }

    private static let timeZones: [String: Place] = {
        var result: [String: Place] = [:]
        for line in lines(of: "timezones") {
            let parts = line.split(separator: "\t", maxSplits: 1).map(String.init)
            if parts.count == 2 { result[parts[0]] = Place(line: parts[1]) }
        }
        return result
    }()

    private static let countries = Dictionary(
        lines(of: "countries").map { $0.components(separatedBy: "\t") }.filter { $0.count == 3 }.map { ($0[0], $0) },
        uniquingKeysWith: { first, _ in first }
    )

    static func countryName(_ code: String) -> String? {
        countries[code].map { tr($0[1], $0[2]) }
    }

    /// The main city of the time zone. Nil if the zone has no place, such as UTC.
    static func of(_ zone: TimeZone) -> Place? { timeZones[zone.identifier] }

    /// Cities that begin with the text, in English or German. Largest first.
    static func search(_ text: String, limit: Int = 5) -> [Place] {
        let start = simplify(text)
        guard !start.isEmpty else { return [] }
        let found = cities.filter { $0.english.hasPrefix(start) || $0.german.hasPrefix(start) }
        // A complete name comes before a larger city with a longer name.
        let complete = found.filter { $0.english == start || $0.german == start }
        let others = found.filter { $0.english != start && $0.german != start }
        return (complete + others).prefix(limit).map(\.place)
    }

    /// Lower case without accents, so that "koln" finds Köln.
    private static func simplify(_ text: String) -> String {
        text.trimmingCharacters(in: .whitespaces)
            .folding(options: [.caseInsensitive, .diacriticInsensitive], locale: Locale(identifier: "en_US_POSIX"))
            .replacingOccurrences(of: "ß", with: "ss")
    }

    private static func lines(of name: String) -> [String] {
        // `swift run` has no app bundle, there the files come from the current folder.
        let url = Bundle.main.url(forResource: name, withExtension: "txt")
            ?? URL(fileURLWithPath: "places/\(name).txt")
        guard let text = try? String(contentsOf: url, encoding: .utf8) else { return [] }
        return text.components(separatedBy: "\n").filter { !$0.isEmpty && !$0.hasPrefix("#") }
    }
}
