import Foundation

/// Local preference only. Choosing a target never starts a translation.
public enum LunelleQuickTranslationTarget: String, CaseIterable {
    case off = "", russian = "ru", english = "en", german = "de", turkish = "tr"

    private static let key = "lunelle.quickTranslation.target.v1"
    public static func current(_ defaults: UserDefaults = .standard) -> Self {
        return Self(rawValue: defaults.string(forKey: key) ?? "") ?? .off
    }
    public func save(_ defaults: UserDefaults = .standard) {
        if self == .off { defaults.removeObject(forKey: Self.key) }
        else { defaults.set(rawValue, forKey: Self.key) }
    }
    public func title(russian ru: Bool) -> String {
        switch self {
        case .off: return ru ? "Выключен" : "Off"
        case .russian: return ru ? "Русский" : "Russian"
        case .english: return ru ? "Английский" : "English"
        case .german: return ru ? "Немецкий" : "German"
        case .turkish: return ru ? "Турецкий" : "Turkish"
        }
    }
    public func actionTitle(russian ru: Bool) -> String {
        if !ru { return "Translate to " + title(russian: false) }
        switch self {
        case .off: return ""
        case .russian: return "Перевести на русский"
        case .english: return "Перевести на английский"
        case .german: return "Перевести на немецкий"
        case .turkish: return "Перевести на турецкий"
        }
    }
    /// No raw message text or account credentials are accepted by the preference/eligibility layer.
    public func allows(native: Bool, offered: Bool, sourceLanguage: String?, isRegularCloudText: Bool, protected: Bool) -> Bool {
        return self != .off && native && offered && sourceLanguage != rawValue && isRegularCloudText && !protected
    }
}
