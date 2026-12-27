import AppKit
import SwiftUI

/// Background of the panel that takes care of its window. It fits the height and reports when the window closes.
/// Focus and `onDisappear` do not work for the latter: the panel loses the focus while one of its menus is open,
/// and its views stay alive while it is closed.
struct PanelWindow: NSViewRepresentable {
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

        /// This view is the background of the panel and always has the size of its content.
        override func setFrameSize(_ newSize: NSSize) {
            super.setFrameSize(newSize)
            DispatchQueue.main.async { [weak self] in self?.shrinkWindow() }
        }

        /// The system enlarges the window with its content, but does not make it smaller again on macOS 26 and newer
        /// if the app was built with an older SDK.
        private func shrinkWindow() {
            guard let window, let content = window.contentView else { return }
            let excess = content.frame.height - frame.height
            guard excess > 1 else { return }
            var newFrame = window.frame
            newFrame.origin.y += excess
            newFrame.size.height -= excess
            window.setFrame(newFrame, display: true)
        }

        @objc private func visibilityChanged() {
            if window?.isVisible == false { onClose() }
        }
    }
}
