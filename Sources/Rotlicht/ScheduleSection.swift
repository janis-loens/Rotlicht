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
                    row(tr("Times", "Zeiten")) {
                        Picker(tr("Times", "Zeiten"), selection: $filter.schedule.followsSun) {
                            Text(tr("Fixed", "Fest")).tag(false)
                            Text(tr("Sunset to sunrise", "Sonnenuntergang")).tag(true)
                        }
                        .labelsHidden()
                        .id(localizer.language)
                        .fixedSize()
                    }
                    if filter.schedule.followsSun {
                        PlaceSearch(schedule: $filter.schedule, accent: accent)
                        Text(sunText).font(.caption).fixedSize(horizontal: false, vertical: true)
                    } else {
                        row(tr("Warmer from", "Wärmer ab")) { timePicker(tr("Evening", "Abends"), minute: $filter.schedule.eveningMinute) }
                        row(tr("Normal from", "Normal ab")) { timePicker(tr("Morning", "Morgens"), minute: $filter.schedule.morningMinute) }
                    }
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
                    row(tr("Warmth by day", "Wärme tagsüber")) {
                        NumberField(
                            label: tr("Warmth by day", "Wärme tagsüber"),
                            unit: "K",
                            range: FilterCurve.warmthRange,
                            value: $filter.schedule.dayKelvin
                        )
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
                            + " " + timeText(end))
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

    /// Today's times.
    private var sunText: String {
        let schedule = filter.schedule
        if let minutes = schedule.sunMinutes(on: Date()) {
            let (evening, morning) = (timeText(date(of: minutes.evening)), timeText(date(of: minutes.morning)))
            return tr("Today: sunset \(evening), sunrise \(morning).", "Heute: Untergang \(evening), Aufgang \(morning).")
        }
        let evening = timeText(date(of: schedule.eveningMinute))
        let morning = timeText(date(of: schedule.morningMinute))
        return tr(
            "No sunset known for today, so \(evening) and \(morning) apply.",
            "Für heute ist kein Sonnenuntergang bekannt, es gelten \(evening) und \(morning)."
        )
    }

    private func timeText(_ date: Date) -> String {
        date.formatted(Date.FormatStyle(date: .omitted, time: .shortened, locale: localizer.timeLocale))
    }

    /// A time on a fixed winter day, so that every time of day exists.
    private func date(of minute: Int) -> Date {
        let calendar = Calendar.current
        let day = calendar.date(from: DateComponents(year: 2026, month: 1, day: 15)) ?? Date()
        return calendar.date(bySettingHour: minute / 60, minute: minute % 60, second: 0, of: day) ?? day
    }

    private func row<Content: View>(_ title: String, @ViewBuilder content: () -> Content) -> some View {
        HStack {
            Text(title)
            Spacer()
            content()
        }
    }

    private func timePicker(_ label: String, minute: Binding<Int>) -> some View {
        let date = Binding<Date>(
            get: { self.date(of: minute.wrappedValue) },
            set: {
                let time = Calendar.current.dateComponents([.hour, .minute], from: $0)
                minute.wrappedValue = (time.hour ?? 0) * 60 + (time.minute ?? 0)
            }
        )
        return DatePicker(label, selection: date, displayedComponents: .hourAndMinute)
            .labelsHidden()
            .environment(\.locale, localizer.timeLocale)
            // The field keeps its old width otherwise.
            .id(localizer.timeFormat)
            .fixedSize()
    }
}
