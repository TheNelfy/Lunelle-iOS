// SPDX-License-Identifier: GPL-2.0-or-later
// Test-only, two disposable simulator installations. No account data.
#if !targetEnvironment(simulator)
#error("Simulator test only")
#endif
import Foundation
import LocalAuthentication
import Security

enum KeychainScope {
    private enum Failure: Error { case unavailable }

    private static func selectedGroup(_ bundle: String) throws -> String {
        // INSERT_INSTALLATION_MARKER
        return group
    }

    static func run() {
        let output = FileManager.default.urls(for: .documentDirectory, in: .userDomainMask)[0]
            .appendingPathComponent("scope-check")
        var lines: [String] = []
        do {
            try exercise(&lines)
        } catch {
            lines.append("FAIL simulator access group or record check")
        }
        try! Data((lines.joined(separator: "\n") + "\n").utf8).write(to: output, options: .atomic)
    }

    private static func exercise(_ lines: inout [String]) throws {
        let bundles = ["QAABCD1234", "QAWXYZ5678"]
        guard let bundle = Bundle.main.bundleIdentifier,
              let index = bundles.firstIndex(where: { bundle == "app.lunelle.codex.scope-test." + $0.lowercased() })
        else { throw Failure.unavailable }
        let group = try selectedGroup(bundle)
        guard group == bundles[index] + "." + bundle else { throw Failure.unavailable }
        lines.append("PASS production installation marker returned this simulator signature's group")

        // Same service, same account label, different groups. Use only a
        // one-byte counter. All calls are explicitly non-interactive.
        let context = LAContext()
        context.interactionNotAllowed = true
        defer { context.invalidate() }
        typealias Request = [String: Any]
        var query: Request = [
            kSecClass as String: kSecClassGenericPassword,
            kSecAttrService as String: "app.lunelle.codex.scope-test",
            kSecAttrAccount as String: "one-byte",
            kSecAttrAccessGroup as String: group,
            kSecAttrSynchronizable as String: false,
            kSecUseAuthenticationContext as String: context
        ]
        func expect(_ status: OSStatus, _ expected: OSStatus = errSecSuccess, line: Int = #line) throws {
            guard status == expected else {
                lines.append("FAIL Security status \(status) at \(line)")
                throw Failure.unavailable
            }
        }
        func read(_ expected: Data?) throws {
            var request = query
            request[kSecReturnData as String] = true
            request[kSecMatchLimit as String] = kSecMatchLimitOne
            var result: CFTypeRef?
            try expect(SecItemCopyMatching(request as CFDictionary, &result),
                       expected == nil ? errSecItemNotFound : errSecSuccess)
            guard result as? Data == expected else { throw Failure.unavailable }
        }
        let updated = Data([UInt8(index + 1)])
        if ProcessInfo.processInfo.arguments.contains("reopened") {
            try read(updated)
            try expect(SecItemDelete(query as CFDictionary))
            try read(nil)
            lines.append("PASS own byte survived process restart and was removed")
            return
        }
        try read(nil)
        var add = query
        add[kSecValueData as String] = Data([0])
        add[kSecAttrAccessible as String] = kSecAttrAccessibleWhenUnlockedThisDeviceOnly
        try expect(SecItemAdd(add as CFDictionary, nil))
        try read(Data([0]))
        try expect(SecItemAdd(add as CFDictionary, nil), errSecDuplicateItem)
        let changes: Request = [kSecValueData as String: updated]
        try expect(SecItemUpdate(query as CFDictionary, changes as CFDictionary))
        try read(updated)
        var attributes = query
        attributes[kSecReturnAttributes as String] = true
        attributes[kSecMatchLimit as String] = kSecMatchLimitAll
        var result: CFTypeRef?
        try expect(SecItemCopyMatching(attributes as CFDictionary, &result))
        guard let rows = result as? [Request], rows.count == 1,
              (rows.first?[kSecAttrAccessGroup as String] as? String) == group else { throw Failure.unavailable }
        lines.append("PASS fresh group, add, duplicate, update, enumerate attributes and read")

        // The simulator may not model passcode or protected reads like a
        // device. Record the OS statuses separately, never authorize a prompt.
        for (name, policy) in [("local", kSecAttrAccessibleWhenPasscodeSetThisDeviceOnly),
                               ("migration", kSecAttrAccessibleWhenUnlocked)] {
            guard let acl = SecAccessControlCreateWithFlags(nil, policy, .userPresence, nil) else {
                throw Failure.unavailable
            }
            query[kSecAttrAccount as String] = "policy-" + name
            var protected = query
            protected[kSecAttrAccessControl as String] = acl
            protected[kSecValueData as String] = Data([0])
            let status = SecItemAdd(protected as CFDictionary, nil)
            guard status == errSecSuccess else {
                lines.append("OBSERVE \(name) protected add \(status)")
                continue
            }
            var request = query
            let locked = LAContext()
            locked.interactionNotAllowed = true
            request[kSecUseAuthenticationContext as String] = locked
            request[kSecReturnData as String] = true
            let readStatus = SecItemCopyMatching(request as CFDictionary, &result)
            locked.invalidate()
            let deleted = SecItemDelete(query as CFDictionary)
            lines.append("OBSERVE \(name) protected add \(status) noninteractive read \(readStatus) delete \(deleted)")
        }
    }
}
