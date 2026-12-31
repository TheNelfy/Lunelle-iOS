// SPDX-License-Identifier: GPL-2.0-or-later
import Foundation

/// The app has no extensions. A re-signer may rename an App Group or omit it entirely.
/// Never alternate between two databases when a previously granted group disappears.
struct LunelleContainer: Equatable {
    enum Failure: Error { case noIdentifier, unavailable, invalidBinding }
    let url: URL
    let group: String?

    static func resolve(bundle: String, advertised: [String], support: URL, files: FileManager = .default,
                        container: (String) -> URL?) throws -> LunelleContainer {
        guard !bundle.isEmpty, !bundle.contains("/"), !bundle.contains("..") else { throw Failure.noIdentifier }
        let own = "group." + bundle
        let canonical = "group.app.lunelle.codex"
        let privateFolder = support.appendingPathComponent("LunelleCodex", isDirectory: true)
        let binding = support.appendingPathComponent("LunelleCodex.container")
        func belongsToCodex(_ group: String) -> Bool {
            if group == own || group == canonical { return true }
            guard group.hasPrefix(canonical + ".") else { return false }
            let team = group.dropFirst(canonical.count + 1)
            return team.utf8.count == 10 && team.utf8.allSatisfy { (65...90).contains($0) || (48...57).contains($0) }
        }

        var marker: String?
        do {
            marker = try String(contentsOf: binding, encoding: .utf8)
        } catch let error as CocoaError where error.code == .fileReadNoSuchFile {
            marker = nil
        }
        let chosen: LunelleContainer
        if let marker, marker != "private" {
            guard belongsToCodex(marker) else { throw Failure.invalidBinding }
            guard let groupURL = container(marker) else { throw Failure.unavailable }
            return LunelleContainer(url: groupURL, group: marker)
        }
        let preferPrivate = marker == "private" || files.fileExists(atPath: privateFolder.path)
        func resolveGroup() -> LunelleContainer? {
            for name in [own] + advertised where belongsToCodex(name) {
                if let url = container(name) { return LunelleContainer(url: url, group: name) }
            }
            return nil
        }
        if !preferPrivate, let result = resolveGroup() {
            chosen = result
        } else {
            try files.createDirectory(at: privateFolder, withIntermediateDirectories: true,
                                      attributes: [.posixPermissions: 0o700])
            chosen = LunelleContainer(url: privateFolder, group: nil)
        }
        if marker == nil {
            try files.createDirectory(at: support, withIntermediateDirectories: true)
            try Data((chosen.group ?? "private").utf8).write(to: binding, options: .atomic)
            #if os(iOS)
            var attributes = URLResourceValues()
            attributes.isExcludedFromBackup = true
            var markerURL = binding
            try markerURL.setResourceValues(attributes)
            #endif
        }
        #if os(iOS)
        if chosen.group == nil {
            var attributes = URLResourceValues()
            attributes.isExcludedFromBackup = true
            var local = privateFolder
            try local.setResourceValues(attributes)
        }
        #endif
        return chosen
    }
}
