import AppKit
import SwiftUI

@main
enum Main {
    static func main() {
        if CommandLine.arguments.contains("--check-schedule") {
            exit(ScheduleCheck.run())
        }
        if CommandLine.arguments.contains("--check") {
            exit(Check.run())
        }
        RotlichtApp.main()
    }
}

struct RotlichtApp: App {
    @NSApplicationDelegateAdaptor(AppDelegate.self) private var delegate
    @ObservedObject private var filter = DisplayFilter.shared

    var body: some Scene {
        MenuBarExtra("Rotlicht", systemImage: filter.isEnabled ? "sun.horizon.fill" : "sun.horizon") {
            ContentView(filter: filter, loginItem: .shared)
        }
        .menuBarExtraStyle(.window)
    }
}

final class AppDelegate: NSObject, NSApplicationDelegate {
    func applicationDidFinishLaunching(_ notification: Notification) {
        // Menu bar only, no Dock icon. The app bundle sets this too, `swift run` has no bundle.
        NSApp.setActivationPolicy(.accessory)
        PanicHotKey.register()
        DisplayFilter.shared.start()
    }

    func applicationWillTerminate(_ notification: Notification) {
        DisplayFilter.shared.stop()
    }
}
