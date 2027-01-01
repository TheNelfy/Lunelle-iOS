// SPDX-License-Identifier: GPL-2.0-or-later
import Foundation

enum LunelleStartupStorage {
    /// The caller supplies ONLY the original App Group URL. Never select, copy, create or bind storage.
    static func validated(_ group: URL?, configureProtection: () throws -> Void) -> URL? {
        guard let group, group.isFileURL else { return nil }
        let files = FileManager.default
        var isDirectory: ObjCBool = false
        guard files.fileExists(atPath: group.path, isDirectory: &isDirectory), isDirectory.boolValue,
              files.isReadableFile(atPath: group.path), files.isWritableFile(atPath: group.path) else { return nil }
        do {
            try configureProtection()
            return group
        } catch {
            // Never continue an account launch with failed protection or disclose the underlying error.
            return nil
        }
    }
}
