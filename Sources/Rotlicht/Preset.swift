import SwiftUI

struct Preset: Identifiable {
    let english: String
    let german: String
    let kelvin: Double
    let color: Color

    var id: Double { kelvin }
    var name: String { tr(english, german) }

    static let all = [
        Preset(english: "Day", german: "Tag", kelvin: 6500, color: Color(red: 0.78, green: 0.86, blue: 0.95)),
        Preset(english: "Afternoon", german: "Nachmittag", kelvin: 4500, color: Color(red: 0.96, green: 0.82, blue: 0.55)),
        Preset(english: "Evening", german: "Abend", kelvin: 2700, color: Color(red: 0.94, green: 0.62, blue: 0.27)),
        Preset(english: "Candle", german: "Kerze", kelvin: 1500, color: Color(red: 0.84, green: 0.36, blue: 0.14)),
        Preset(english: "Red light", german: "Rotlicht", kelvin: 500, color: Color(red: 0.60, green: 0.10, blue: 0.09)),
    ]
}
