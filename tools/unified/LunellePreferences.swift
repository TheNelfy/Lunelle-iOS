import Foundation

/// One shared installation-local preference. No account or remote configuration.
public enum LunellePreferences {
    public static let formattingKey = "Lunelle.Chat.FormattingToolbar.v1"
    public static let formattingChanged = Notification.Name("Lunelle.Chat.FormattingToolbar.changed")

    public static var formattingToolbarEnabled: Bool {
        return toolbarEnabled(in: .standard)
    }

    public static func toolbarEnabled(in defaults: UserDefaults) -> Bool {
        // Existing users keep the original behavior; only explicit false disables it.
        guard defaults.object(forKey: formattingKey) != nil else { return true }
        return defaults.bool(forKey: formattingKey)
    }

    public static func setFormattingToolbarEnabled(_ enabled: Bool) {
        guard enabled != formattingToolbarEnabled else { return }
        UserDefaults.standard.set(enabled, forKey: formattingKey)
        NotificationCenter.default.post(name: formattingChanged, object: nil)
    }
}
