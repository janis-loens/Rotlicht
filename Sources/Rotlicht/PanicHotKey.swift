import Carbon.HIToolbox

/// Global shortcut Ctrl + Option + Cmd + 0 that turns the filter off.
/// Carbon hot keys need no accessibility permission.
enum PanicHotKey {
    private static var hotKey: EventHotKeyRef?

    @discardableResult
    static func register() -> Bool {
        var eventType = EventTypeSpec(
            eventClass: OSType(kEventClassKeyboard),
            eventKind: UInt32(kEventHotKeyPressed)
        )
        let installed = InstallEventHandler(GetApplicationEventTarget(), { _, _, _ in
            DisplayFilter.shared.isEnabled = false
            return noErr
        }, 1, &eventType, nil, nil)
        guard installed == noErr else { return false }

        let id = EventHotKeyID(signature: OSType(0x524F_544C), id: 1) // "ROTL"
        let modifiers = UInt32(controlKey | optionKey | cmdKey)
        return RegisterEventHotKey(
            UInt32(kVK_ANSI_0), modifiers, id, GetApplicationEventTarget(), 0, &hotKey
        ) == noErr
    }
}
