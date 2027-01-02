// SPDX-License-Identifier: GPL-2.0-or-later
import Foundation
import XCTest
import Postbox
import SwiftSignalKit
@testable import TelegramCore

/// Only the disposable StateSyncFixture manager is used. Its records are never
/// opened as logged-in accounts. All data is synthetic and deliberately inert.
final class LunelleAccountManagerTests: StateSyncTestCase {
    private let owner = "app.lunelle.codex.fixture"

    func testCodexContactsRequireOptInAfterFreshRestoreAndPreserveExistingChoice() {
        self.fixture.transaction { transaction -> Void in
            let key = PreferencesKeys.contactsSettings
            transaction.updatePreferencesEntry(key: key, { _ in nil })
            lunelleInitializeRestoredContacts(transaction: transaction)
            XCTAssertEqual(transaction.getPreferencesEntry(key: key)?.get(ContactsSettings.self)?.synchronizeContacts, false)
            for enabled in [true, false] {
                initializedAppSettingsAfterLogin(transaction: transaction, appVersion: "13.5", syncContacts: enabled)
                lunelleInitializeRestoredContacts(transaction: transaction)
                XCTAssertEqual(transaction.getPreferencesEntry(key: key)?.get(ContactsSettings.self)?.synchronizeContacts, enabled)
            }
        }
    }

    private func backup(_ number: Int64, time: TimeInterval) throws -> LunelleAccountBackup {
        let peer = PeerId(namespace: Namespaces.Peer.CloudUser, id: PeerId.Id._internalFromInt64Value(number)).toInt64()
        let zero = Data(count: 256)
        let data = AccountBackupData(masterDatacenterId: 2, peerId: peer,
            masterDatacenterKey: zero, masterDatacenterKeyId: 17,
            notificationEncryptionKeyId: nil, notificationEncryptionKey: nil,
            additionalDatacenterKeys: [4: AccountBackupData.DatacenterKey(id: 4, keyId: 20, key: zero)])
        let source = LunelleAccountBackup.Record(id: AccountRecordId(rawValue: number), attributes: [
            .environment(AccountEnvironmentAttribute(environment: .production)),
            .backupData(AccountBackupDataAttribute(data: data))
        ], temporarySessionId: nil)
        let item = try XCTUnwrap(LunelleAccountBackup.make(source, peer: peer, title: "Fixture",
            owner: self.owner, now: Date(timeIntervalSince1970: time)))
        let decoded = try JSONDecoder().decode(LunelleAccountBackup.self, from: JSONEncoder().encode(item))
        XCTAssertEqual(decoded.userId, number)
        return decoded
    }

    private func restore(_ items: [LunelleAccountBackup], login: AccountRecordId?,
                         active: Set<Int64> = [], otherOwner: Bool = false) throws -> Int {
        let shared: StateSyncFixture = self.fixture
        let value = (restore: items, owner: otherOwner ? "other" : self.owner)
        // INSERT_THE_APPLICATION_RESTORE_TRANSACTION
        return try XCTUnwrap(self.fixture.wait(restored))
    }

    private func beginLogin() throws -> AccountRecordId {
        return try XCTUnwrap(self.fixture.wait(self.fixture.accountManager.transaction { transaction -> AccountRecordId in
            return transaction.createAuth([.environment(AccountEnvironmentAttribute(environment: .production))])!.id
        }))
    }

    func testCodexAccountRestoreCommitsOnceAndFinishesTheCorrectLogin() throws {
        let login = try self.beginLogin()
        let first = try self.backup(5_123_456_789, time: 100)
        let second = try self.backup(999, time: 200)
        XCTAssertEqual(try self.restore([first, second, first], login: login), 2)
        XCTAssertEqual(try self.restore([first, second], login: login), -1)
        XCTAssertEqual(try self.restore([first, second], login: nil), 0)
        let result = try XCTUnwrap(self.fixture.wait(self.fixture.accountManager.transaction { transaction in
            return (transaction.getRecords(), transaction.getCurrent()?.0, transaction.getCurrentAuth()?.id)
        }))
        XCTAssertEqual(result.0.count, 2)
        XCTAssertNil(result.2)
        let selected = try XCTUnwrap(result.0.first(where: { $0.id == result.1 }))
        XCTAssertTrue(LunelleAccountBackup.payload(selected) == second.data)
        let records = try JSONDecoder().decode([LunelleAccountBackup.Record].self, from: JSONEncoder().encode(result.0))
        XCTAssertEqual(Set(records.compactMap { LunelleAccountBackup.payload($0)?.peerId }),
                       Set([first.data.peerId, second.data.peerId]))
        for record in records {
            let order = record.attributes.compactMap { attribute -> Int32? in
                if case let .sortOrder(value) = attribute { return value.order }
                return nil
            }
            XCTAssertEqual(order, record.id == selected.id ? [1] : [2])
        }
    }

    func testCodexAccountRestoreRejectsStaleLoginForeignOwnerAndActiveUser() throws {
        let firstLogin = try self.beginLogin()
        let newLogin = try self.beginLogin()
        let item = try self.backup(812, time: 100)
        XCTAssertEqual(try self.restore([item], login: firstLogin), -1)
        XCTAssertEqual(try self.restore([item], login: newLogin, otherOwner: true), 0)
        XCTAssertEqual(try self.restore([item], login: newLogin, active: [item.data.peerId]), 0)
        let intact = try XCTUnwrap(self.fixture.wait(self.fixture.accountManager.transaction { transaction in
            return transaction.getRecords().isEmpty && transaction.getCurrentAuth()?.id == newLogin
        }))
        XCTAssertTrue(intact)
        XCTAssertEqual(try self.restore([item], login: newLogin), 1)
        let nextLogin = try self.beginLogin()
        let other = try self.backup(813, time: 200)
        XCTAssertEqual(try self.restore([other], login: nextLogin), -1)
    }
}
