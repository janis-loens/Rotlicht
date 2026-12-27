import AppKit
import SwiftUI

struct ContentView: View {
    @ObservedObject var filter: DisplayFilter
    @ObservedObject var loginItem: LoginItem
    @ObservedObject private var localizer = Localizer.shared

    // Written out like in `NumberField`, because the `@State` macro needs Xcode.
    private let expandedState = State(initialValue: false)
    private var isExpanded: Bool {
        get { expandedState.wrappedValue }
        nonmutating set { expandedState.wrappedValue = newValue }
    }

    private let accent = Color(red: 0.95, green: 0.55, blue: 0.22)

    var body: some View {
        VStack(alignment: .leading, spacing: 16) {
            HStack {
                Text("Rotlicht").font(.title3.weight(.semibold))
                Spacer()
                Toggle("Filter", isOn: $filter.isEnabled)
                    .toggleStyle(.switch)
                    .labelsHidden()
                    .tint(accent)
            }

            VStack(spacing: 14) {
                sliderRow(
                    label: tr("Warmth", "Wärme"),
                    unit: "K",
                    range: FilterCurve.warmthRange,
                    number: manualKelvin,
                    colors: Preset.all.map(\.color),
                    position: warmth
                )
                sliderRow(
                    label: tr("Brightness", "Helligkeit"),
                    unit: "%",
                    range: FilterCurve.brightnessRange.lowerBound * 100...FilterCurve.brightnessRange.upperBound * 100,
                    number: brightnessPercent,
                    colors: [.white.opacity(0.35), .white],
                    position: brightness
                )
                presetRow
            }
            .disabled(!filter.isEnabled)
            .opacity(filter.isEnabled ? 1 : 0.45)

            if isExpanded { settings }
            expandButton
        }
        .padding(18)
        .frame(width: 320)
        .background {
            LinearGradient(
                colors: [Color(white: 0.11), glow],
                startPoint: .top,
                endPoint: .bottom
            )
        }
        .environment(\.colorScheme, .dark)
        .onAppear(perform: refresh)
        .onReceive(NotificationCenter.default.publisher(for: NSWindow.didBecomeKeyNotification)) { _ in refresh() }
        // The panel always opens small.
        .background { CloseObserver { isExpanded = false } }
    }

    /// Everything that is rarely changed. Hidden until the arrow is clicked.
    private var settings: some View {
        VStack(alignment: .leading, spacing: 16) {
            Divider()
            flickerFreeRow
            Divider()
            ScheduleSection(filter: filter, accent: accent)
            Divider()
            loginRow
            VStack(spacing: 8) {
                choiceRow(tr("Language", "Sprache"), selection: $localizer.choice, name: \.name)
                choiceRow(tr("Time format", "Uhrzeitformat"), selection: $localizer.timeFormat, name: \.name)
            }

            HStack {
                Text(tr("Turn off now: ⌃⌥⌘0", "Sofort aus: ⌃⌥⌘0"))
                    .font(.caption)
                    .foregroundStyle(.secondary)
                Spacer()
                Button(tr("Quit", "Beenden")) { NSApp.terminate(nil) }
                    .buttonStyle(.plain)
                    .font(.caption)
                    .foregroundStyle(accent)
            }
        }
    }

    private var expandButton: some View {
        Button {
            isExpanded.toggle()
        } label: {
            Image(systemName: isExpanded ? "chevron.up" : "chevron.down")
                .font(.body.weight(.semibold))
                .foregroundStyle(.secondary)
                .frame(maxWidth: .infinity)
                .frame(height: 18)
                .contentShape(Rectangle())
        }
        .buttonStyle(.plain)
        .help(expandText)
        .accessibilityLabel(expandText)
        // Together with the padding of the panel, the space below equals the space above.
        .padding(.bottom, -6)
    }

    private var expandText: String {
        isExpanded ? tr("Hide settings", "Einstellungen ausblenden") : tr("Show settings", "Einstellungen anzeigen")
    }

    /// These can change in the system settings while the panel is closed.
    private func refresh() {
        filter.refreshAutomaticBacklight()
        loginItem.refresh()
    }

    /// Lower edge of the window, warmer with a warmer filter.
    private var glow: Color {
        let strength = filter.isEnabled ? warmth.wrappedValue : 0
        return Color(
            red: 0.12 + 0.24 * strength,
            green: 0.12 + 0.02 * strength,
            blue: 0.13 - 0.08 * strength
        )
    }

    private func sliderRow(
        label: String, unit: String, range: ClosedRange<Double>, number: Binding<Double>,
        colors: [Color], position: Binding<Double>
    ) -> some View {
        VStack(spacing: 4) {
            HStack {
                Text(label)
                Spacer()
                NumberField(label: label, unit: unit, range: range, value: number)
            }
            .font(.callout)
            .foregroundStyle(.secondary)
            GradientSlider(
                label: label,
                valueText: "\(Int(number.wrappedValue.rounded())) \(unit)",
                colors: colors,
                value: position
            )
        }
    }

    private var presetRow: some View {
        HStack(spacing: 8) {
            ForEach(Preset.all) { preset in
                let isSelected = abs(filter.kelvin - preset.kelvin) < 1
                Button {
                    filter.setKelvin(preset.kelvin)
                } label: {
                    RoundedRectangle(cornerRadius: 8)
                        .fill(preset.color.gradient)
                        .frame(height: 34)
                        .overlay {
                            RoundedRectangle(cornerRadius: 8)
                                .strokeBorder(.white.opacity(isSelected ? 0.9 : 0.12), lineWidth: isSelected ? 2 : 1)
                        }
                }
                .buttonStyle(.plain)
                .help("\(preset.name), \(Int(preset.kelvin)) K")
                .accessibilityLabel(preset.name)
                .accessibilityAddTraits(isSelected ? .isSelected : [])
            }
        }
    }

    private var flickerFreeRow: some View {
        VStack(alignment: .leading, spacing: 6) {
            HStack {
                Text("Flicker-Free")
                Spacer()
                Toggle("Flicker-Free", isOn: Binding(
                    get: { filter.isFlickerFree },
                    set: { filter.setFlickerFree($0) }
                ))
                .toggleStyle(.switch)
                .controlSize(.small)
                .labelsHidden()
                .tint(accent)
                .disabled(!filter.isEnabled || !filter.canControlBacklight)
            }

            Text(flickerFreeHint)
                .font(.caption)
                .foregroundStyle(.secondary)
                .fixedSize(horizontal: false, vertical: true)

            if filter.isFlickerFree && filter.hasAutomaticBacklight {
                Button(tr(
                    "Turn off “Automatically adjust brightness” in Settings",
                    "„Automatische Helligkeit“ in den Einstellungen ausschalten"
                )) {
                    openDisplaySettings()
                }
                .buttonStyle(.plain)
                .font(.caption)
                .foregroundStyle(accent)
            }
        }
    }

    private var loginRow: some View {
        VStack(alignment: .leading, spacing: 6) {
            HStack {
                Text(tr("Start at login", "Beim Anmelden starten"))
                Spacer()
                Toggle(tr("Start at login", "Beim Anmelden starten"), isOn: Binding(
                    get: { loginItem.isOn },
                    set: { loginItem.set($0) }
                ))
                .toggleStyle(.switch)
                .controlSize(.small)
                .labelsHidden()
                .tint(accent)
                .disabled(!loginItem.isAvailable)
            }
            if loginItem.status == .requiresApproval {
                Button(tr(
                    "Allow in Settings under “Login Items”",
                    "In den Einstellungen unter „Anmeldeobjekte“ erlauben"
                )) { loginItem.openSettings() }
                    .buttonStyle(.plain)
                    .font(.caption)
                    .foregroundStyle(accent)
            }
            if let errorText = loginItem.errorText {
                Text(errorText)
                    .font(.caption)
                    .foregroundStyle(.secondary)
                    .fixedSize(horizontal: false, vertical: true)
            }
        }
    }

    /// Menu with all options and "System", which is stored as nil.
    private func choiceRow<Choice: Hashable & CaseIterable>(
        _ title: String, selection: Binding<Choice?>, name: KeyPath<Choice, String>
    ) -> some View {
        HStack {
            Text(title)
            Spacer()
            Picker(title, selection: selection) {
                Text("System").tag(Choice?.none)
                ForEach(Array(Choice.allCases), id: \.self) { choice in
                    Text(choice[keyPath: name]).tag(Choice?.some(choice))
                }
            }
            .labelsHidden()
            .fixedSize()
        }
    }

    private var flickerFreeHint: String {
        guard filter.canControlBacklight else {
            return tr(
                "The backlight cannot be controlled on this Mac.",
                "Die Hintergrundbeleuchtung lässt sich auf diesem Mac nicht steuern."
            )
        }
        return tr(
            "Keeps the backlight at 100% and dims with the colors only. Uses more battery.",
            "Hält die Hintergrundbeleuchtung auf 100 % und dimmt nur über die Farben. Braucht mehr Akku."
        )
    }

    private func openDisplaySettings() {
        guard let url = URL(string: "x-apple.systempreferences:com.apple.Displays-Settings.extension") else { return }
        NSWorkspace.shared.open(url)
    }

    private var manualKelvin: Binding<Double> {
        Binding(get: { filter.kelvin }, set: { filter.setKelvin($0) })
    }

    /// Reversed, so that moving right makes the screen warmer.
    private var warmth: Binding<Double> {
        let range = FilterCurve.warmthRange
        let span = range.upperBound - range.lowerBound
        return Binding(
            get: { (range.upperBound - filter.kelvin) / span },
            set: { filter.setKelvin(range.upperBound - $0 * span) }
        )
    }

    private var brightnessPercent: Binding<Double> {
        Binding(
            get: { filter.brightness * 100 },
            set: { filter.brightness = $0 / 100 }
        )
    }

    private var brightness: Binding<Double> {
        let range = FilterCurve.brightnessRange
        let span = range.upperBound - range.lowerBound
        return Binding(
            get: { (filter.brightness - range.lowerBound) / span },
            set: { filter.brightness = range.lowerBound + $0 * span }
        )
    }
}
