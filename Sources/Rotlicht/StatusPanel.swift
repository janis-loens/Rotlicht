import AppKit
import Combine
import SwiftUI

/// What the panel shows. Kept outside of the views, because closing the panel resets it.
final class PanelState: ObservableObject {
    @Published var isExpanded = false
}

/// The icon in the menu bar and the panel below it.
///
/// `MenuBarExtra` resizes its window a moment after its content, which flickers when the settings fold out.
/// This window always keeps its full height. It is transparent, and only the panel at its top is visible.
final class StatusPanel: NSObject {
    /// Transparent space around the panel for its shadow.
    private static let margin: CGFloat = 24
    private static let gap: CGFloat = 6

    private let state = PanelState()
    private let item = NSStatusBar.system.statusItem(withLength: NSStatusItem.squareLength)
    private let window = KeyPanel(
        contentRect: .zero, styleMask: [.borderless, .nonactivatingPanel], backing: .buffered, defer: true
    )
    private var iconUpdates: AnyCancellable?
    private var outsideClicks: Any?

    init(filter: DisplayFilter, loginItem: LoginItem) {
        super.init()

        item.button?.target = self
        item.button?.action = #selector(toggle)
        item.button?.sendAction(on: .leftMouseDown)
        iconUpdates = filter.$isEnabled.sink { [weak self] isEnabled in
            self?.item.button?.image = NSImage(
                systemSymbolName: isEnabled ? "sun.horizon.fill" : "sun.horizon",
                accessibilityDescription: "Rotlicht"
            )
        }

        let content = NSHostingView(rootView: PanelContainer(
            content: ContentView(filter: filter, loginItem: loginItem, state: state),
            margin: Self.margin, gap: Self.gap
        ))
        // The window sets the size, not the content.
        content.sizingOptions = []
        window.contentView = content
        window.onCancel = { [weak self] in self?.close() }
        window.isOpaque = false
        window.backgroundColor = .clear
        window.hasShadow = false
        window.level = .statusBar
        window.animationBehavior = .none
        window.hidesOnDeactivate = false
        window.isReleasedWhenClosed = false
        window.collectionBehavior = [.moveToActiveSpace, .fullScreenAuxiliary, .ignoresCycle]
        window.appearance = NSAppearance(named: .darkAqua)

        // The panel loses the focus while one of its menus is open, so that must not close it.
        let workspace = NSWorkspace.shared.notificationCenter
        workspace.addObserver(
            self, selector: #selector(appChanged),
            name: NSWorkspace.didActivateApplicationNotification, object: nil
        )
        workspace.addObserver(
            self, selector: #selector(close), name: NSWorkspace.activeSpaceDidChangeNotification, object: nil
        )
        NotificationCenter.default.addObserver(
            self, selector: #selector(close), name: NSApplication.didChangeScreenParametersNotification, object: nil
        )
    }

    @objc private func toggle() {
        if window.isVisible { close() } else { open() }
    }

    private func open() {
        guard let button = item.button, let bar = button.window, let screen = bar.screen ?? NSScreen.main else { return }
        let width = ContentView.width + 2 * Self.margin
        let visible = screen.visibleFrame
        let icon = bar.convertToScreen(button.convert(button.bounds, to: nil))
        // Left edges aligned like in system menus, but always inside the screen.
        let left = max(min(icon.minX, visible.maxX - ContentView.width - 8), visible.minX + 8)
        let top = min(icon.minY, visible.maxY)
        window.setFrame(
            NSRect(x: left - Self.margin, y: visible.minY, width: width, height: top - visible.minY), display: true
        )
        window.makeKeyAndOrderFront(nil)
        // The button resets its highlight at the end of the click.
        DispatchQueue.main.async { [weak self] in
            guard let self else { return }
            self.item.button?.highlight(self.window.isVisible)
        }
        outsideClicks = NSEvent.addGlobalMonitorForEvents(matching: [.leftMouseDown, .rightMouseDown]) { [weak self] _ in
            self?.close()
        }
    }

    @objc private func close() {
        guard window.isVisible else { return }
        outsideClicks.map(NSEvent.removeMonitor)
        outsideClicks = nil
        window.orderOut(nil)
        item.button?.highlight(false)
        // The panel always opens small.
        state.isExpanded = false
    }

    @objc private func appChanged(_ notification: Notification) {
        let app = notification.userInfo?[NSWorkspace.applicationUserInfoKey] as? NSRunningApplication
        if app != .current { close() }
    }
}

/// Takes keyboard input for the text fields although it has no title bar.
private final class KeyPanel: NSPanel {
    var onCancel: () -> Void = {}

    override var canBecomeKey: Bool { true }

    override func cancelOperation(_ sender: Any?) { onCancel() }
}

/// Shape and shadow of the panel, at the top of the transparent window.
private struct PanelContainer: View {
    let content: ContentView
    let margin: CGFloat
    let gap: CGFloat

    private let shape = RoundedRectangle(cornerRadius: 14, style: .continuous)

    var body: some View {
        content
            .clipShape(shape)
            .overlay { shape.strokeBorder(.white.opacity(0.14)) }
            .background { shape.fill(.black).shadow(color: .black.opacity(0.35), radius: 9, y: 4) }
            .padding(.horizontal, margin)
            .padding(.top, gap)
            .frame(maxWidth: .infinity, maxHeight: .infinity, alignment: .top)
            .ignoresSafeArea()
    }
}
