// SPDX-License-Identifier: GPL-2.0-or-later
import Foundation

@main enum StorageTests {
    private enum StubFailure: Error { case protection }
    static func main() throws {
        // Injected resolver and configuration only. No real group, Keychain or Telegram data.
        let files = FileManager.default
        let fixture = files.temporaryDirectory.appendingPathComponent(UUID().uuidString, isDirectory: true)
        try files.createDirectory(at: fixture, withIntermediateDirectories: false)
        defer { try? files.removeItem(at: fixture) }
        let neverCreated = fixture.appendingPathComponent("resolver-owned", isDirectory: true)
        var events: [String] = []
        func attempt(_ url: URL?, fail: Bool = false) -> Result<URL, LunelleStartupFailure> {
            events = []
            return LunelleStartupStorage.prepare(configureProtection: {
                events.append("configure")
                if fail { throw StubFailure.protection }
            }, resolveGroup: {
                events.append("resolve")
                return url
            })
        }
        precondition(attempt(fixture, fail: true) == .failure(.protectionConfiguration))
        precondition(events == ["configure"])
        precondition(attempt(nil) == .failure(.unavailableAppGroup))
        precondition(events == ["configure", "resolve"])
        precondition(attempt(URL(string: "about:blank")) == .failure(.unavailableAppGroup))
        precondition(attempt(fixture) == .success(fixture))
        precondition(events == ["configure", "resolve"])
        // The resolver is the authority; the helper must not make root permission
        // probes or create files. A synthetic URL can model a sandbox root that
        // POSIX helpers would falsely reject; production uses only the OS group API.
        precondition(attempt(neverCreated) == .success(neverCreated))
        let contents = try files.contentsOfDirectory(atPath: fixture.path)
        precondition(contents.isEmpty)
        print("PASS: native order restored; missing group and actual protection errors stop with distinct codes; no filesystem probing or storage mutation.")
    }
}
