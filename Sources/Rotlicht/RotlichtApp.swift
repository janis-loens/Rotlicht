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

    var body: some Scene {
        // An app needs a scene. The delegate creates the panel, and this one never opens.
        Settings { EmptyView() }
            .commands { CommandGroup(replacing: .appSettings) {} }
    }
}

final class AppDelegate: NSObject, NSApplicationDelegate {
    private var panel: StatusPanel?

    func applicationDidFinishLaunching(_ notification: Notification) {
        // Menu bar only, no Dock icon. The app bundle sets this too, `swift run` has no bundle.
        NSApp.setActivationPolicy(.accessory)
        PanicHotKey.register()
        DisplayFilter.shared.start()
        panel = StatusPanel(filter: .shared, loginItem: .shared)
    }

    func applicationWillTerminate(_ notification: Notification) {
        DisplayFilter.shared.stop()
    }
}
