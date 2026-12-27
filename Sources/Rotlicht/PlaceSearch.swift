import SwiftUI

/// Text field that finds a city while typing. An empty field takes the city of the time zone.
struct PlaceSearch: View {
    @Binding var schedule: Schedule
    let accent: Color
    @ObservedObject private var localizer = Localizer.shared

    // Written out like in `NumberField`, because the `@State` macro needs Xcode.
    private let textState = State(initialValue: "")
    private var text: String {
        get { textState.wrappedValue }
        nonmutating set { textState.wrappedValue = newValue }
    }
    private let hoverState = State(initialValue: false)
    @FocusState private var isFocused: Bool

    init(schedule: Binding<Schedule>, accent: Color) {
        _schedule = schedule
        self.accent = accent
    }

    var body: some View {
        VStack(alignment: .leading, spacing: 6) {
            HStack(spacing: 5) {
                HStack(spacing: 5) {
                    Text(tr("City", "Stadt"))
                    Image(systemName: "info.circle").accessibilityLabel(explanation)
                }
                // The word and a small margin count as well, because the icon alone is hard to hit.
                .padding(.trailing, 6)
                .contentShape(Rectangle())
                .onHover { hoverState.wrappedValue = $0 }
                Spacer()
                TextField(placeholder, text: textState.projectedValue)
                    .textFieldStyle(.plain)
                    .labelsHidden()
                    .multilineTextAlignment(.trailing)
                    .focused($isFocused)
                    .frame(width: 140)
                    .padding(.horizontal, 6)
                    .padding(.vertical, 2)
                    .background(.white.opacity(isFocused ? 0.16 : 0.08), in: RoundedRectangle(cornerRadius: 5))
                    .onSubmit(submit)
                    .onExitCommand { text = chosenName }
                    .accessibilityLabel(tr("City", "Stadt"))
            }
            // A tooltip would not appear, because the app of a menu bar panel is not active.
            if hoverState.wrappedValue {
                Text(explanation).font(.caption).fixedSize(horizontal: false, vertical: true)
            }
            ForEach(found, id: \.line) { place in
                Button(place.label) { choose(place) }
                    .buttonStyle(.plain)
                    .font(.caption)
                    .foregroundStyle(accent)
                    .frame(maxWidth: .infinity, alignment: .trailing)
            }
        }
        .onAppear { text = chosenName }
        .onChange(of: chosenName) { name in text = name }
    }

    private var explanation: String {
        tr(
            "Optional. With the nearest larger city, sunset and sunrise are more accurate. "
                + "Without it, they are estimated from your time zone.",
            "Freiwillig. Mit der nächsten größeren Stadt sind Sonnenuntergang und Sonnenaufgang genauer. "
                + "Ohne Angabe werden sie aus deiner Zeitzone geschätzt."
        )
    }

    /// Empty for the city of the time zone, which only appears as a hint.
    private var chosenName: String { schedule.place.flatMap(Place.init)?.name ?? "" }

    private var placeholder: String { schedule.usedPlace()?.name ?? tr("Search", "Suchen") }

    private var found: [Place] { text == chosenName ? [] : Places.search(text) }

    private func submit() {
        if text.trimmingCharacters(in: .whitespaces).isEmpty {
            choose(nil)
        } else if let first = found.first {
            choose(first)
        }
    }

    private func choose(_ place: Place?) {
        schedule.place = place?.line
        text = place?.name ?? ""
    }
}
