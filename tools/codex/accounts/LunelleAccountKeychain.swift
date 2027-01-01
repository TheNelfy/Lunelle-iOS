// SPDX-License-Identifier: GPL-2.0-or-later
import Foundation
import LocalAuthentication
import Security

/// Only accessible after explicit device owner authentication. No export, file,
/// shared suite, or iCloud synchronization. Each backup is a separate item.
final class LunelleAccountKeychain {
    enum Failure: Error { case rejected, unavailable, invalid }

    private static let queue = DispatchQueue(label: "app.lunelle.codex.account-backup", qos: .userInitiated)
    private let query: [String: Any]
    let owner: String

    private init(auth: LAContext) throws {
        guard let bundle = Bundle.main.bundleIdentifier, !bundle.isEmpty else { throw Failure.unavailable }
        self.owner = bundle

        // Ask Security for this installation's actual default access group. Never
        // enumerate any other service or use a hard-coded signing team.
        let marker: [String: Any] = [
            kSecClass as String: kSecClassGenericPassword,
            kSecAttrAccount as String: UUID().uuidString,
            kSecAttrService as String: bundle + ".codex.scope",
            kSecAttrSynchronizable as String: false
        ]
        var add = marker
        add[kSecReturnAttributes as String] = true
        add[kSecValueData as String] = Data()
        add[kSecAttrAccessible as String] = kSecAttrAccessibleWhenUnlockedThisDeviceOnly
        var result: CFTypeRef?
        guard SecItemAdd(add as CFDictionary, &result) == errSecSuccess else { throw Failure.unavailable }
        guard SecItemDelete(marker as CFDictionary) == errSecSuccess,
              let attrs = result as? [String: Any],
              let group = attrs[kSecAttrAccessGroup as String] as? String,
              !group.hasPrefix("group."),
              group.split(separator: ".", maxSplits: 1).last.map(String.init) == bundle else {
            throw Failure.unavailable
        }
        self.query = [
            kSecClass as String: kSecClassGenericPassword,
            kSecAttrService as String: bundle + ".codex.account-backup.v1",
            kSecAttrAccessGroup as String: group,
            kSecAttrSynchronizable as String: false,
            kSecUseAuthenticationContext as String: auth
        ]
    }

    static func access<T>(reason: String, perform: @escaping (LunelleAccountKeychain) throws -> T,
                          completion: @escaping (Result<T, Failure>) -> Void) {
        let auth = LAContext()
        auth.evaluatePolicy(.deviceOwnerAuthentication, localizedReason: reason) { ok, _ in
            guard ok else {
                auth.invalidate()
                DispatchQueue.main.async { completion(.failure(.rejected)) }
                return
            }
            queue.async {
                defer { auth.invalidate() }
                let result: Result<T, Failure>
                do {
                    result = .success(try perform(LunelleAccountKeychain(auth: auth)))
                } catch let failure as Failure {
                    result = .failure(failure)
                } catch {
                    result = .failure(.invalid)
                }
                DispatchQueue.main.async { completion(result) }
            }
        }
    }

    func save(_ item: LunelleAccountBackup) throws {
        let id = item.data.peerId
        guard item.valid(owner: owner, peer: id) else { throw Failure.invalid }
        // Only the explicit migration action opts into normal encrypted
        // Keychain backup semantics. Neither class enables iCloud sync.
        let protection = item.migratable ? kSecAttrAccessibleWhenUnlocked : kSecAttrAccessibleWhenPasscodeSetThisDeviceOnly
        guard let acl = SecAccessControlCreateWithFlags(nil, protection, .userPresence, nil) else { throw Failure.unavailable }
        let bytes = try JSONEncoder().encode(item)
        var match = self.query
        match[kSecAttrAccount as String] = item.accountKey
        var insert = match
        insert[kSecValueData as String] = bytes
        insert[kSecAttrAccessControl as String] = acl
        var status = SecItemAdd(insert as CFDictionary, nil)
        if status == errSecDuplicateItem {
            status = SecItemUpdate(match as CFDictionary, [kSecValueData as String: bytes] as CFDictionary)
        }
        guard status == errSecSuccess else { throw Failure.unavailable }
        // Do not delete the previous copy until the new item is readable.
        let restored = try self.read(label: item.accountKey)
        guard restored.data == item.data else { throw Failure.invalid }
        try self.erase(label: LunelleAccountBackup.key(id, migration: !item.migratable))
    }

    private func read(label: String) throws -> LunelleAccountBackup {
        var request = self.query
        request[kSecAttrAccount as String] = label
        request[kSecReturnData as String] = true
        request[kSecMatchLimit as String] = kSecMatchLimitOne
        var result: CFTypeRef?
        let status = SecItemCopyMatching(request as CFDictionary, &result)
        guard status == errSecSuccess, let bytes = result as? Data else { throw Failure.unavailable }
        guard let item = try? JSONDecoder().decode(LunelleAccountBackup.self, from: bytes),
              item.matches(accountKey: label, owner: self.owner) else { throw Failure.invalid }
        return item
    }

    func load() throws -> (items: [LunelleAccountBackup], invalid: Int) {
        // iOS password queries cannot reliably return all protected data at
        // once. Enumerate attributes, then authenticate each exact account.
        var match = self.query
        match[kSecReturnAttributes as String] = true
        match[kSecMatchLimit as String] = kSecMatchLimitAll
        var result: CFTypeRef?
        let status = SecItemCopyMatching(match as CFDictionary, &result)
        if status == errSecItemNotFound { return ([], 0) }
        guard status == errSecSuccess, let rows = result as? [[String: Any]] else { throw Failure.unavailable }
        var items: [Int64: LunelleAccountBackup] = [:]
        var invalid = 0
        for row in rows {
            guard let label = row[kSecAttrAccount as String] as? String else { invalid += 1; continue }
            do {
                let item = try self.read(label: label)
                if let previous = items[item.data.peerId], previous.savedAt > item.savedAt { continue }
                items[item.data.peerId] = item
            } catch Failure.invalid {
                invalid += 1
            }
        }
        return (Array(items.values), invalid)
    }

    func remove(id: Int64?) throws {
        if let id {
            try self.erase(label: LunelleAccountBackup.key(id, migration: false))
            try self.erase(label: LunelleAccountBackup.key(id, migration: true))
        } else {
            try self.erase(label: nil)
        }
    }

    private func erase(label: String?) throws {
        var match = self.query
        if let label { match[kSecAttrAccount as String] = label }
        let status = SecItemDelete(match as CFDictionary)
        guard status == errSecSuccess || status == errSecItemNotFound else { throw Failure.unavailable }
    }
}
