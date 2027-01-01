import Foundation

let name = "LunelleTranslatorTests." + UUID().uuidString
let defaults = UserDefaults(suiteName: name)!
defer { defaults.removePersistentDomain(forName: name) }
precondition(LunelleQuickTranslationTarget.current(defaults) == .off)
let targets = LunelleQuickTranslationTarget.allCases
for language in targets {
    language.save(defaults)
    precondition(LunelleQuickTranslationTarget.current(defaults) == language)
    precondition(!language.title(russian: true).isEmpty)
    precondition(!language.title(russian: false).isEmpty)
    for native in [true, false] {
        for offered in [true, false] {
            for regular in [true, false] {
                for protected in [true, false] {
                    for source in [nil, "en", "ru", "de", "tr", "fr"] as [String?] {
                        let allowed = language.allows(native: native, offered: offered, sourceLanguage: source, isRegularCloudText: regular, protected: protected)
                        precondition(allowed == (language != .off && native && offered && regular && !protected && source != language.rawValue))
                    }
                }
            }
        }
    }
}
defaults.set("https://invalid.example", forKey: "lunelle.quickTranslation.target.v1")
precondition(LunelleQuickTranslationTarget.current(defaults) == .off)
LunelleQuickTranslationTarget.off.save(defaults)
precondition(defaults.object(forKey: "lunelle.quickTranslation.target.v1") == nil)
print("PASS: local opt-in, four target languages, corrupt/unknown setting fails closed, 480 eligibility combinations")
