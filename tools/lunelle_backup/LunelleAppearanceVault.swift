import Foundation
import Security
import LocalAuthentication

enum LunelleVaultFailure: Error {
    case missing, cancelled, unavailable, invalid, wrongGroup, keychain(OSStatus)

    static func status(_ status: OSStatus) -> LunelleVaultFailure {
        switch status {
        case errSecItemNotFound: return .missing
        case errSecUserCanceled: return .cancelled
        case errSecInteractionNotAllowed, errSecNotAvailable, errSecAuthFailed: return .unavailable
        case errSecMissingEntitlement: return .wrongGroup
        default: return .keychain(status)
        }
    }
}

enum LunelleAppearanceVault {
    enum Operation {
        case save(LunelleAppearanceSnapshot), restore, remove
    }
    static let badgeKey = "Lunelle.Appearance.ChatTitleBadge.v1"
    static let badgeChanged = Notification.Name("Lunelle.Appearance.ChatTitleBadge.changed")
    private static let queue = DispatchQueue(label: "Lunelle.AppearanceBackup.v1")

    // Side-loading may change the signing prefix and bundle ID. Ask Keychain
    // for only the attributes of a fresh, uniquely named empty marker we create.
    // Never query a group-less item or enumerate pre-existing Keychain records.
    private static func appGroup(bundle: String) throws -> String {
        let marker: [String: Any] = [
            kSecClass as String: kSecClassGenericPassword,
            kSecAttrService as String: bundle + ".lunelle.appearance-group-probe",
            kSecAttrAccount as String: UUID().uuidString,
            kSecAttrSynchronizable as String: false
        ]
        var add = marker
        add[kSecAttrAccessible as String] = kSecAttrAccessibleWhenUnlockedThisDeviceOnly
        add[kSecValueData as String] = Data()
        add[kSecReturnAttributes as String] = true
        var result: CFTypeRef?
        let status = SecItemAdd(add as CFDictionary, &result)
        guard status == errSecSuccess else { throw LunelleVaultFailure.status(status) }
        // Only the exact random identifier created above is eligible for cleanup.
        let cleanup = SecItemDelete(marker as CFDictionary)
        guard cleanup == errSecSuccess else { throw LunelleVaultFailure.status(cleanup) }
        guard let attrs = result as? [String: Any], let group = attrs[kSecAttrAccessGroup as String] as? String,
              let separator = group.firstIndex(of: "."), group.index(after: separator) < group.endIndex,
              String(group[group.index(after: separator)...]) == bundle else { throw LunelleVaultFailure.wrongGroup }
        return group
    }

    static func perform(_ operation: Operation, reason: String, completion: @escaping (Result<LunelleAppearanceSnapshot?, LunelleVaultFailure>) -> Void) {
        let auth = LAContext()
        auth.evaluatePolicy(.deviceOwnerAuthentication, localizedReason: reason) { ok, error in
            guard ok else {
                let code = (error as NSError?)?.code
                let cancelled = [LAError.Code.userCancel.rawValue, LAError.Code.appCancel.rawValue, LAError.Code.systemCancel.rawValue].contains { $0 == code }
                auth.invalidate()
                DispatchQueue.main.async { completion(.failure(cancelled ? .cancelled : .unavailable)) }
                return
            }
            queue.async {
                defer { auth.invalidate() }
                let result: Result<LunelleAppearanceSnapshot?, LunelleVaultFailure>
                do {
                    guard let bundle = Bundle.main.bundleIdentifier, !bundle.isEmpty else { throw LunelleVaultFailure.wrongGroup }
                    var query: [String: Any] = [
                        kSecClass as String: kSecClassGenericPassword,
                        kSecAttrAccessGroup as String: try appGroup(bundle: bundle),
                        kSecAttrService as String: bundle + ".lunelle.appearance-backup",
                        kSecAttrAccount as String: "appearance",
                        kSecAttrSynchronizable as String: false,
                        kSecUseAuthenticationContext as String: auth
                    ]
                    switch operation {
                    case let .save(snapshot):
                        guard let acl = SecAccessControlCreateWithFlags(nil, kSecAttrAccessibleWhenPasscodeSetThisDeviceOnly, .userPresence, nil) else { throw LunelleVaultFailure.unavailable }
                        var add = query
                        add[kSecAttrAccessControl as String] = acl
                        add[kSecValueData as String] = snapshot.encoded
                        var status = SecItemAdd(add as CFDictionary, nil)
                        if status == errSecDuplicateItem {
                            // Existing backup remains intact if update fails or is cancelled.
                            let update = [kSecValueData as String: snapshot.encoded]
                            status = SecItemUpdate(query as CFDictionary, update as CFDictionary)
                        }
                        guard status == errSecSuccess else { throw LunelleVaultFailure.status(status) }
                        result = .success(nil)
                    case .restore:
                        query[kSecMatchLimit as String] = kSecMatchLimitOne
                        query[kSecReturnData as String] = true
                        var value: CFTypeRef?
                        let status = SecItemCopyMatching(query as CFDictionary, &value)
                        guard status == errSecSuccess else { throw LunelleVaultFailure.status(status) }
                        guard let data = value as? Data, let snapshot = LunelleAppearanceSnapshot(data: data) else { throw LunelleVaultFailure.invalid }
                        result = .success(snapshot)
                    case .remove:
                        let status = SecItemDelete(query as CFDictionary)
                        guard status == errSecSuccess else { throw LunelleVaultFailure.status(status) }
                        result = .success(nil)
                    }
                } catch let error as LunelleVaultFailure {
                    result = .failure(error)
                } catch {
                    result = .failure(.unavailable)
                }
                DispatchQueue.main.async { completion(result) }
            }
        }
    }
}
