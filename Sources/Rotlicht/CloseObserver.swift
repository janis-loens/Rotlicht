import AppKit
import SwiftUI

/// Reports when the window that contains this view closes. Focus and `onDisappear` do not work for this:
/// the panel loses the focus while one of its menus is open, and its views stay alive while it is closed.
struct CloseObserver: NSViewRepresentable {
    let onClose: () -> Void

    func makeNSView(context: Context) -> ObservingView { ObservingView() }

    func updateNSView(_ view: ObservingView, context: Context) { view.onClose = onClose }

    final class ObservingView: NSView {
        var onClose: () -> Void = {}

        override func viewDidMoveToWindow() {
            super.viewDidMoveToWindow()
            NotificationCenter.default.removeObserver(self)
            if let window {
                NotificationCenter.default.addObserver(
                    self, selector: #selector(visibilityChanged),
                    name: NSWindow.didChangeOcclusionStateNotification, object: window
                )
            }
        }

        @objc private func visibilityChanged() {
            if window?.isVisible == false { onClose() }
        }
    }
}
