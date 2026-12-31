import Foundation

// Uses the exact Foundation preference read by the real composer.
// A generated suite is deliberately unrelated to standard, app group or Keychain.
let suite = "LunelleFixture." + UUID().uuidString
guard let defaults = UserDefaults(suiteName: suite) else { fatalError("Cannot create isolated fixture") }
defer { defaults.removePersistentDomain(forName: suite) }
precondition(LunellePreferences.toolbarEnabled(in: defaults) == true, "v1 compatibility: absent choice is ON")
defaults.set(false, forKey: LunellePreferences.formattingKey)
precondition(LunellePreferences.toolbarEnabled(in: defaults) == false, "explicit OFF")
defaults.set(true, forKey: LunellePreferences.formattingKey)
precondition(LunellePreferences.toolbarEnabled(in: defaults) == true, "explicit ON")
defaults.removeObject(forKey: LunellePreferences.formattingKey)
precondition(LunellePreferences.toolbarEnabled(in: defaults) == true, "new installation behavior")
print("Verified Lunelle formatting default and persisted toggle in isolated UserDefaults")
