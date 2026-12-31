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
        guard let acl = SecAccessControlCreateWithFlags(nil, kSecAttrAccessibleWhenPasscodeSetThisDeviceOnly,
                                                       .userPresence, nil) else { throw Failure.unavailable }
        let bytes = try JSONEncoder().encode(item)
        var match = self.query
        match[kSecAttrAccount as String] = String(id)
        var insert = match
        insert[kSecValueData as String] = bytes
        insert[kSecAttrAccessControl as String] = acl
        var status = SecItemAdd(insert as CFDictionary, nil)
        if status == errSecDuplicateItem {
            status = SecItemUpdate(match as CFDictionary, [kSecValueData as String: bytes] as CFDictionary)
        }
        guard status == errSecSuccess else { throw Failure.unavailable }
    }

    func load(id: Int64? = nil) throws -> [LunelleAccountBackup] {
        var match = self.query
        if let id { match[kSecAttrAccount as String] = String(id) }
        match[kSecReturnData as String] = true
        match[kSecReturnAttributes as String] = true
        match[kSecMatchLimit as String] = kSecMatchLimitAll
        var result: CFTypeRef?
        let status = SecItemCopyMatching(match as CFDictionary, &result)
        if status == errSecItemNotFound { return [] }
        guard status == errSecSuccess, let rows = result as? [[String: Any]] else { throw Failure.unavailable }
        return try rows.map { row in
            guard let bytes = row[kSecValueData as String] as? Data,
                  let label = row[kSecAttrAccount as String] as? String, let key = Int64(label),
                  let item = try? JSONDecoder().decode(LunelleAccountBackup.self, from: bytes),
                  item.valid(owner: owner, peer: key), id == nil || id == key else { throw Failure.invalid }
            return item
        }
    }

    func remove(id: Int64?) throws {
        var match = self.query
        if let id { match[kSecAttrAccount as String] = String(id) }
        let status = SecItemDelete(match as CFDictionary)
        guard status == errSecSuccess || status == errSecItemNotFound else { throw Failure.unavailable }
    }
}
