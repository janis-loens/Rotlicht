import Combine
import Foundation

enum Language: String, CaseIterable {
    case german = "de"
    case english = "en"

    /// German for a German system, otherwise English.
    static var ofSystem: Language {
        Locale.preferredLanguages.first?.hasPrefix("de") == true ? .german : .english
    }

    /// Always in the language itself, so that it can be found in every language.
    var name: String {
        switch self {
        case .german: return "Deutsch"
        case .english: return "English"
        }
    }
}

/// How times are shown. Both options look the same in every language.
enum TimeFormat: String, CaseIterable {
    case hours24 = "24"
    case hours12 = "12"

    var name: String {
        switch self {
        case .hours24: return "24 h"
        case .hours12: return "am/pm"
        }
    }

    /// A region that uses this format.
    var locale: Locale {
        switch self {
        case .hours24: return Locale(identifier: "en_GB")
        case .hours12: return Locale(identifier: "en_US")
        }
    }
}

/// Language and time format of the app. Views that show text observe this, so that a change takes effect at once.
final class Localizer: ObservableObject {
    static let shared = Localizer()

    private enum Key {
        static let language = "language"
        static let timeFormat = "timeFormat"
    }

    /// Nil follows the system.
    @Published var choice: Language? {
        didSet { UserDefaults.standard.set(choice?.rawValue, forKey: Key.language) }
    }

    /// Nil follows the system.
    @Published var timeFormat: TimeFormat? {
        didSet { UserDefaults.standard.set(timeFormat?.rawValue, forKey: Key.timeFormat) }
    }

    /// For everything that shows a time.
    var timeLocale: Locale { timeFormat?.locale ?? .current }

    var language: Language { choice ?? .ofSystem }

    private init() {
        let defaults = UserDefaults.standard
        _choice = Published(initialValue: defaults.string(forKey: Key.language).flatMap(Language.init))
        _timeFormat = Published(initialValue: defaults.string(forKey: Key.timeFormat).flatMap(TimeFormat.init))
    }
}

/// Text in the current language.
func tr(_ english: String, _ german: String) -> String {
    Localizer.shared.language == .german ? german : english
}
