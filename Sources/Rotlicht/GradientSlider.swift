import SwiftUI

/// Slider with a colored track. `value` runs from 0 to 1.
struct GradientSlider: View {
    let label: String
    let valueText: String
    let colors: [Color]
    @Binding var value: Double

    private let knob = CGSize(width: 26, height: 18)

    var body: some View {
        GeometryReader { geometry in
            let travel = max(geometry.size.width - knob.width, 1)
            let x = travel * min(max(value, 0), 1)

            ZStack(alignment: .leading) {
                Capsule()
                    .fill(.white.opacity(0.18))
                    .frame(height: 6)
                LinearGradient(colors: colors, startPoint: .leading, endPoint: .trailing)
                    .frame(height: 6)
                    .mask(alignment: .leading) {
                        Capsule().frame(width: x + knob.width / 2)
                    }
                Capsule()
                    .fill(.white)
                    .shadow(color: .black.opacity(0.35), radius: 2, y: 1)
                    .frame(width: knob.width, height: knob.height)
                    .offset(x: x)
            }
            .frame(maxHeight: .infinity)
            .contentShape(Rectangle())
            .gesture(
                DragGesture(minimumDistance: 0).onChanged { drag in
                    value = min(max((drag.location.x - knob.width / 2) / travel, 0), 1)
                }
            )
        }
        .frame(height: 24)
        .accessibilityElement()
        .accessibilityLabel(label)
        .accessibilityValue(valueText)
        .accessibilityAdjustableAction { direction in
            let step = direction == .increment ? 0.05 : -0.05
            value = min(max(value + step, 0), 1)
        }
    }
}
