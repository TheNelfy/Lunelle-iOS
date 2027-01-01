import Foundation

/// Device-local preference only. No account/peer identifiers or display values are persisted.
public enum LunelleStreamerPreferences {
    private static let key = "lunelle.privacy.streamer.v1"
    public static let changed = Notification.Name("lunelle.privacy.streamer.changed.v1")

    public static var enabled: Bool { UserDefaults.standard.bool(forKey: key) }

    public static func setEnabled(_ value: Bool) {
        guard value != enabled else { return }
        UserDefaults.standard.set(value, forKey: key)
        NotificationCenter.default.post(name: changed, object: nil)
    }

    public static func shouldCover(enabled: Bool, sceneActive: Bool, captured: Bool) -> Bool {
        return enabled && (!sceneActive || captured)
    }
}
