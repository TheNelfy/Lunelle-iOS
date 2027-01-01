// SPDX-License-Identifier: GPL-2.0-or-later
import Foundation

enum LunelleStartupFailure: String, Error {
    case unavailableAppGroup = "L01"
    case protectionConfiguration = "L02"
}

enum LunelleStartupStorage {
    /// Keep the native Telegram launch order. FileManager supplies the only allowed
    /// container URL; never probe its root with POSIX permission predicates, which
    /// do not reliably reflect sandboxed iOS container access. Never fall back to
    /// a different directory or bypass an actual protection configuration error.
    static func prepare(configureProtection: () throws -> Void, resolveGroup: () -> URL?) -> Result<URL, LunelleStartupFailure> {
        do {
            try configureProtection()
        } catch {
            return .failure(.protectionConfiguration)
        }
        guard let group = resolveGroup(), group.isFileURL else {
            return .failure(.unavailableAppGroup)
        }
        return .success(group)
    }
}
