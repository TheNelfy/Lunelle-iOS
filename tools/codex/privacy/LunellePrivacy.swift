// SPDX-License-Identifier: GPL-2.0-or-later
import Foundation

/// Installation preferences. No account identifiers, inputs or traffic are stored here.
public enum LunellePrivacy {
    public enum Flag: String, CaseIterable {
        case hidePhone
        case shield
        case systemKeyboard
        case directWebMedia
        case networkFallback

        public var key: String { "app.lunelle.codex.privacy." + self.rawValue }
        public var defaultValue: Bool {
            switch self {
            case .hidePhone, .shield, .systemKeyboard: return true
            case .directWebMedia, .networkFallback: return false
            }
        }
    }

    public static let changed = Notification.Name("app.lunelle.codex.privacy.changed")

    public static func isEnabled(_ flag: Flag, defaults: UserDefaults = .standard) -> Bool {
        return defaults.object(forKey: flag.key) as? Bool ?? flag.defaultValue
    }

    public static func set(_ flag: Flag, _ enabled: Bool, defaults: UserDefaults = .standard) {
        guard isEnabled(flag, defaults: defaults) != enabled else { return }
        defaults.set(enabled, forKey: flag.key)
        NotificationCenter.default.post(name: changed, object: nil)
    }

    public static func settingsPhone(_ number: @autoclosure () -> String, defaults: UserDefaults = .standard) -> String {
        return isEnabled(.hidePhone, defaults: defaults) ? "••••" : number()
    }
}
