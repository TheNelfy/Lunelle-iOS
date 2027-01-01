import Foundation

@main struct AccountTests {
    static func main() throws {
        typealias Backup = LunelleAccountBackup
        typealias Record = Backup.Record
        typealias Attribute = TelegramAccountManagerTypes.Attribute
        let fixture = "app.lunelle.test"
        func record(_ peer: Int64, count: Int = 256, extra: [Attribute] = []) -> Record {
            let sample = AccountBackupData(masterDatacenterId: 2, peerId: peer,
                                           masterDatacenterKey: Data(repeating: 0, count: count), masterDatacenterKeyId: 17,
                                           notificationEncryptionKeyId: nil, notificationEncryptionKey: nil, additionalDatacenterKeys: [:])
            return Record(attributes: [.backupData(AccountBackupDataAttribute(data: sample))] + extra)
        }
        func save(_ record: Record, peer: Int64 = 42) -> Backup? {
            Backup.make(record, peer: peer, title: String(repeating: "☽", count: 100), owner: fixture)
        }
        for excluded: Attribute in [.loggedOut, .supportUserInfo, .environment(AccountEnvironmentAttribute(environment: .test))] {
            precondition(save(record(42, extra: [excluded])) == nil)
        }
        var temp = record(42)
        temp.temporarySessionId = 3
        precondition(save(temp) == nil)
        precondition(save(record(42, count: 0)) == nil)
        precondition(save(record(42, count: 255)) == nil)
        precondition(save(Record(attributes: [])) == nil)
        precondition(save(record(50)) == nil)
        precondition(save(record(0), peer: 0) == nil)
        precondition(save(record(-1), peer: -1) == nil)
        precondition(save(record(1 << 32), peer: 1 << 32) == nil)
        let packed: Int64 = (1 << 35) + 10
        let large = save(record(packed), peer: packed)!
        precondition(large.userId == 4_294_967_306)
        let item = save(record(42))!
        let transferable = Backup.make(record(42), peer: 42, title: "demo", owner: fixture, migration: true)!
        precondition(transferable.migratable && !item.migratable && transferable.accountKey != item.accountKey)
        precondition(transferable.matches(accountKey: "m-42", owner: fixture))
        precondition(!transferable.matches(accountKey: "42", owner: fixture))
        precondition(!item.matches(accountKey: "m-42", owner: fixture))
        precondition(!item.matches(accountKey: "42", owner: "other"))
        var old = try JSONSerialization.jsonObject(with: JSONEncoder().encode(item)) as! [String: Any]
        old.removeValue(forKey: "allowsMigration")
        let legacy = try JSONDecoder().decode(Backup.self, from: JSONSerialization.data(withJSONObject: old))
        precondition(!legacy.migratable && legacy.accountKey == item.accountKey)
        let restored = try JSONDecoder().decode(Backup.self, from: JSONEncoder().encode(item))
        precondition(restored.data == item.data && restored.title.count == 80)
        precondition(!restored.valid(owner: "app.lunelle.other", peer: 42))
        precondition(!restored.valid(owner: fixture, peer: 99))
        var stored = [record(42, extra: [.sortOrder(AccountSortOrderAttribute(order: 44))])]
        let next = Backup.missing([item, large, item, large], records: stored, active: [], owner: fixture)
        precondition(next.count == 1 && next[0].0.userId == large.userId && next[0].1 == 45)
        precondition(Backup.missing([large], records: [], active: [packed], owner: fixture).isEmpty)
        precondition(Backup.missing([large], records: [], active: [], owner: "unknown").isEmpty)
        stored.append(Record(attributes: [.sortOrder(AccountSortOrderAttribute(order: Int32.max))]))
        precondition(Backup.missing([large], records: stored, active: [], owner: fixture).isEmpty)
        let items = (1...1001).map { save(record(Int64($0)), peer: Int64($0))! }
        let plan = Backup.missing(items + items, records: [], active: [42], owner: fixture)
        precondition(plan.count == 1000 && Set(plan.map { $0.1 }).count == 1000)
        print("Account backup model passed: production, packed IDs, invalid scope, deduplication, order overflow, 1001 synthetic accounts")
    }
}
