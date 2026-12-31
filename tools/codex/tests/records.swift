// A fixture for the manager only. The actual 13.5 Codable backup and attribute
// definitions are compiled verbatim by test.sh without the unused Postbox import.
enum Namespaces { enum Peer { static let CloudUser = 0 } }
enum EnginePeer {
    struct Id {
        let namespace: Int
        let id: Value
        struct Value {
            let number: Int64
            func _internalGetInt64Value() -> Int64 { number }
        }
        init(_ value: Int64) {
            self.namespace = Int((value >> 32) & 7)
            self.id = Value(number: ((value >> 35) << 32) | (value & 0xffffffff))
        }
    }
}
enum TelegramAccountManagerTypes {
    enum Attribute {
        case backupData(AccountBackupDataAttribute)
        case environment(AccountEnvironmentAttribute)
        case sortOrder(AccountSortOrderAttribute)
        case loggedOut, supportUserInfo
    }
}
struct AccountRecord<Attribute> {
    var temporarySessionId: Int64? = nil
    let attributes: [Attribute]
}
