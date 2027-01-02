// SPDX-License-Identifier: GPL-2.0-or-later
import Foundation

// TelegramCore has no UI dependency. This preference is shared with the
// Display switch via the app's own UserDefaults domain.
func lunelleAllowsWebMedia(_ value: String, defaults: UserDefaults = .standard) -> Bool {
    guard defaults.object(forKey: "app.lunelle.codex.privacy.directWebMedia") as? Bool == true,
          let components = URLComponents(string: value),
          components.scheme?.lowercased() == "https",
          components.host?.isEmpty == false,
          components.user == nil,
          components.password == nil else {
        return false
    }
    return true
}
