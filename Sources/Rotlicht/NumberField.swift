import SwiftUI

/// Editable number with a unit. Return or leaving the field applies the input, Escape discards it.
struct NumberField: View {
    let label: String
    let unit: String
    let range: ClosedRange<Double>
    @Binding var value: Double
    @ObservedObject private var localizer = Localizer.shared

    // Written out, because `@State` is a macro in the macOS 27 SDK and its plugin
    // is missing in the Command Line Tools. This way the app builds without Xcode.
    private let textState = State(initialValue: "")
    private var text: String {
        get { textState.wrappedValue }
        nonmutating set { textState.wrappedValue = newValue }
    }
    @FocusState private var isFocused: Bool

    var body: some View {
        HStack(spacing: 4) {
            TextField(label, text: textState.projectedValue)
                .textFieldStyle(.plain)
                .labelsHidden()
                .multilineTextAlignment(.trailing)
                .monospacedDigit()
                .focused($isFocused)
                .frame(width: 44)
                .padding(.horizontal, 6)
                .padding(.vertical, 2)
                .background(.white.opacity(isFocused ? 0.16 : 0.08), in: RoundedRectangle(cornerRadius: 5))
                .onSubmit(apply)
                .onExitCommand {
                    text = formatted
                    isFocused = false
                }
                .help(tr("Type a number and press Return", "Zahl eingeben und mit Return bestätigen"))
                .accessibilityLabel(label)
            Text(unit)
                .frame(width: 14, alignment: .leading)
        }
        .onAppear { text = formatted }
        .onChange(of: value) { _ in text = formatted }
        .onChange(of: isFocused) { focused in
            if !focused { apply() }
        }
    }

    private var formatted: String { "\(Int(value.rounded()))" }

    private func apply() {
        // Unchanged text must not round the exact slider value.
        guard text != formatted else { return }
        if let number = Self.parse(text) {
            value = min(max(number, range.lowerBound), range.upperBound)
        }
        text = formatted
    }

    /// Accepts "5000", "5000K", "5.000 K" and "42,5 %".
    static func parse(_ input: String) -> Double? {
        let number = input
            .replacingOccurrences(of: #"\s"#, with: "", options: .regularExpression)
            .replacingOccurrences(of: #"[kK%]$"#, with: "", options: .regularExpression)
            .replacingOccurrences(of: #"[.,](?=\d{3}$)"#, with: "", options: .regularExpression)
            .replacingOccurrences(of: ",", with: ".")
        guard let value = Double(number), value.isFinite else { return nil }
        return value
    }
}
