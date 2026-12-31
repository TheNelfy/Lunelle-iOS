import Foundation

@main struct ContainerTests {
    static func main() throws {
        let base = FileManager.default.temporaryDirectory.appendingPathComponent(UUID().uuidString)
        defer { try? FileManager.default.removeItem(at: base) }
        let app = "app.lunelle.codex"
        let alt = app + ".A1B2C3D4E5"
        let group = base.appendingPathComponent("group")
        let support = base.appendingPathComponent("support")
        let wrong = ["group.app.lunelle.messenger", "group.app.lunelle.codex.malicious", "group.app.lunelle.codex.ABCDEFGHI/"]
        let normal = try LunelleContainer.resolve(bundle: alt, advertised: wrong, support: support) { name in
            precondition(name == "group." + alt)
            return group
        }
        precondition(normal.group == "group." + alt && normal.url == group)
        do {
            _ = try LunelleContainer.resolve(bundle: alt, advertised: [], support: support) { _ in nil }
            fatalError("An update would have silently forked the user's database")
        } catch LunelleContainer.Failure.unavailable {}
        let localSupport = base.appendingPathComponent("local")
        let local = try LunelleContainer.resolve(bundle: app, advertised: wrong, support: localSupport) { name in
            precondition(!wrong.contains(name))
            return nil
        }
        precondition(local.group == nil && FileManager.default.fileExists(atPath: local.url.path))
        let reopened = try LunelleContainer.resolve(bundle: app, advertised: [], support: localSupport) { _ in
            fatalError("A later grant must not hide the existing database")
        }
        precondition(local == reopened)
        let alias = try LunelleContainer.resolve(bundle: "com.A1B2C3D4E5." + app, advertised: wrong + ["group." + alt],
                                                support: base.appendingPathComponent("legacy")) { name in
            precondition(!wrong.contains(name))
            return name == "group." + alt ? group : nil
        }
        precondition(alias.group == "group." + alt)
        try wrong[0].write(to: support.appendingPathComponent("LunelleCodex.container"), atomically: true, encoding: .utf8)
        do {
            _ = try LunelleContainer.resolve(bundle: app, advertised: [], support: support) { _ in group }
            fatalError("Accepted a foreign marker")
        } catch LunelleContainer.Failure.invalidBinding {}
        print("Container selection passed: team suffix, alias, isolation, sticky app-only storage, group loss, binding validation")
    }
}
