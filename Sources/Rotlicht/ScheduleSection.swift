import SwiftUI

struct ScheduleSection: View {
    @ObservedObject var filter: DisplayFilter
    @ObservedObject private var localizer = Localizer.shared
    let accent: Color

    var body: some View {
        VStack(alignment: .leading, spacing: 8) {
            HStack {
                Text(tr("Schedule", "Zeitplan"))
                Spacer()
                Toggle(tr("Schedule", "Zeitplan"), isOn: $filter.schedule.isOn)
                    .toggleStyle(.switch)
                    .controlSize(.small)
                    .labelsHidden()
                    .tint(accent)
            }

            if filter.schedule.isOn {
                Group {
                    row(tr("Warmer from", "Abends wärmer ab")) { timePicker(tr("Evening", "Abends"), minute: $filter.schedule.eveningMinute) }
                    row(tr("Normal from", "Morgens normal ab")) { timePicker(tr("Morning", "Morgens"), minute: $filter.schedule.morningMinute) }
                    row(tr("Transition", "Übergang")) {
                        Picker(tr("Transition", "Übergang"), selection: $filter.schedule.transitionMinutes) {
                            ForEach(Schedule.transitions, id: \.self) { minutes in
                                Text(minutes == 0 ? tr("Instant", "Sofort") : tr("\(minutes) min", "\(minutes) Min.")).tag(minutes)
                            }
                        }
                        .labelsHidden()
                        // The menu keeps its old entries otherwise.
                        .id(localizer.language)
                        .fixedSize()
                    }
                    row(tr("Warmth at night", "Wärme nachts")) {
                        NumberField(
                            label: tr("Warmth at night", "Wärme nachts"),
                            unit: "K",
                            range: FilterCurve.warmthRange,
                            value: $filter.schedule.nightKelvin
                        )
                    }
                }
                .font(.callout)
                .foregroundStyle(.secondary)

                if let end = filter.manualUntil {
                    HStack {
                        Text(tr("Set by hand until", "Von Hand eingestellt bis")
                            + " " + end.formatted(date: .omitted, time: .shortened))
                            .foregroundStyle(.secondary)
                        Spacer()
                        Button(tr("Back to schedule", "Zurück zum Plan")) { filter.resumeSchedule() }
                            .buttonStyle(.plain)
                            .foregroundStyle(accent)
                    }
                    .font(.caption)
                }
            }
        }
    }

    private func row<Content: View>(_ title: String, @ViewBuilder content: () -> Content) -> some View {
        HStack {
            Text(title)
            Spacer()
            content()
        }
    }

    private func timePicker(_ label: String, minute: Binding<Int>) -> some View {
        // A fixed winter day, so that every time of day exists.
        let calendar = Calendar.current
        let day = calendar.date(from: DateComponents(year: 2026, month: 1, day: 15)) ?? Date()
        let date = Binding<Date>(
            get: {
                calendar.date(bySettingHour: minute.wrappedValue / 60, minute: minute.wrappedValue % 60, second: 0, of: day) ?? day
            },
            set: {
                let time = calendar.dateComponents([.hour, .minute], from: $0)
                minute.wrappedValue = (time.hour ?? 0) * 60 + (time.minute ?? 0)
            }
        )
        return DatePicker(label, selection: date, displayedComponents: .hourAndMinute)
            .labelsHidden()
            .fixedSize()
    }
}
