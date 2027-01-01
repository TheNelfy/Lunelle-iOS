// SPDX-License-Identifier: GPL-2.0-or-later
import Foundation

@main enum StorageTests {
    private enum StubFailure: Error { case protection }
    static func main() throws {
        // Disposable fixture only; never touch an App Group, Keychain or a Telegram data directory.
        let files = FileManager.default
        let directory = files.temporaryDirectory.appendingPathComponent(UUID().uuidString, isDirectory: true)
        try files.createDirectory(at: directory, withIntermediateDirectories: false)
        defer { try? files.removeItem(at: directory) }
        let file = directory.appendingPathComponent("regular-file")
        try Data().write(to: file)
        var calls = 0
        for candidate: URL? in [nil, URL(string: "about:blank"), directory.appendingPathComponent("absent"), file] {
            precondition(LunelleStartupStorage.validated(candidate, configureProtection: { calls += 1 }) == nil)
        }
        precondition(calls == 0)
        let before = try files.contentsOfDirectory(atPath: directory.path)
        precondition(LunelleStartupStorage.validated(directory, configureProtection: {
            calls += 1
            throw StubFailure.protection
        }) == nil)
        precondition(calls == 1)
        precondition(LunelleStartupStorage.validated(directory, configureProtection: { calls += 1 }) == directory)
        precondition(calls == 2)
        let after = try files.contentsOfDirectory(atPath: directory.path)
        precondition(before == after)
        print("Verified non-file/nil/missing/regular-file stops, protection failure, unchanged success URL and unchanged directory.")
    }
}
