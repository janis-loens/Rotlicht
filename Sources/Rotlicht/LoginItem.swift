import Combine
import Foundation
import ServiceManagement

/// Starts the app at login. Works only from the app bundle, not with `swift run`.
final class LoginItem: ObservableObject {
    static let shared = LoginItem()

    let isAvailable = Bundle.main.bundleURL.pathExtension == "app"
    @Published private(set) var status = SMAppService.mainApp.status
    @Published private(set) var errorText: String?

    var isOn: Bool { status == .enabled || status == .requiresApproval }

    func refresh() {
        status = SMAppService.mainApp.status
    }

    func set(_ isOn: Bool) {
        do {
            if isOn {
                try SMAppService.mainApp.register()
            } else {
                try SMAppService.mainApp.unregister()
            }
            errorText = nil
        } catch {
            errorText = error.localizedDescription
        }
        refresh()
    }

    func openSettings() {
        SMAppService.openSystemSettingsLoginItems()
    }
}
