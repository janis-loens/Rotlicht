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

/// Language of the app. Views that show text observe this, so that a change takes effect at once.
final class Localizer: ObservableObject {
    static let shared = Localizer()

    private static let key = "language"

    /// Nil follows the system.
    @Published var choice: Language? {
        didSet { UserDefaults.standard.set(choice?.rawValue, forKey: Self.key) }
    }

    var language: Language { choice ?? .ofSystem }

    private init() {
        let stored = UserDefaults.standard.string(forKey: Self.key).flatMap(Language.init)
        _choice = Published(initialValue: stored)
    }
}

/// Text in the current language.
func tr(_ english: String, _ german: String) -> String {
    Localizer.shared.language == .german ? german : english
}
